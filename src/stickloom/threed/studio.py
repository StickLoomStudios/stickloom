"""Local data-only StickLoom 3D production driver."""
import argparse
from contextlib import contextmanager
import csv
from datetime import datetime, timezone
import hashlib
import itertools
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading
from time import monotonic, perf_counter
import traceback
from zipfile import ZIP_DEFLATED, ZipFile

from .engine.contract import ContractError, ROOT, load_input, read_json, require, sha_file
from .engine.finishing import mix_audio
from ..media import executable, job_cancel_file
from ..voice import check_model, MODEL_HASHES
from PIL import Image, ImageDraw

NO_WINDOW=getattr(subprocess,"CREATE_NO_WINDOW",0)


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def save(path,value):
    pending=path.with_suffix(path.suffix+".tmp")
    pending.write_text(json.dumps(value,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    pending.replace(path)


def identity(data):
    return hashlib.sha256(json.dumps(data,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def existing(path):
    return read_json(path) if path.is_file() else {}


def cache_record(path):
    try:
        record = existing(path)
    except (ValueError, OSError):
        return {}
    return record if isinstance(record, dict) else {}


def live_pid(pid):
    if not pid:
        return False
    if os.name=="nt":
        import ctypes
        kernel=ctypes.windll.kernel32
        kernel.OpenProcess.restype=ctypes.c_void_p
        handle=kernel.OpenProcess(0x100000,False,pid)
        if not handle:
            return kernel.GetLastError()!=87  # Access denied and unknown errors remain locked.
        try:
            return kernel.WaitForSingleObject(ctypes.c_void_p(handle),0)!=0
        finally:
            kernel.CloseHandle(ctypes.c_void_p(handle))
    try:
        os.kill(pid,0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


@contextmanager
def queue_lock(root):
    root.mkdir(parents=True,exist_ok=True)
    lock=root/".queue.lock"
    try:
        with lock.open("x",encoding="utf-8") as f:
            json.dump({"queue_pid":os.getpid(),"child_pid":None,"started":now()},f)
    except FileExistsError as error:
        raise ContractError(f"{lock} exists. Inspect the recorded PIDs or run unlock after both exit.") from error
    try:
        yield lock
    finally:
        value=existing(lock)
        if not live_pid(value.get("child_pid")):
            lock.unlink(missing_ok=True)


def unlock(root):
    file=root/".queue.lock"
    if not file.exists():
        print("Queue is unlocked.")
        return
    data=read_json(file)
    require(type(data.get("queue_pid")) is int,"unlock","unexpected lock contents")
    require(not any(live_pid(data.get(k)) for k in ("queue_pid","child_pid")),"unlock","queue or child process is still active")
    file.unlink()
    print("Removed the inactive queue lock.")


def output(command):
    return subprocess.check_output(list(map(str,command)),cwd=ROOT,stderr=subprocess.STDOUT,timeout=30,
                                   creationflags=NO_WINDOW).decode("utf-8","replace")


def call(command,log,lock):
    command=list(map(str,command))
    start=perf_counter()
    with log.open("a",encoding="utf-8") as f:
        f.write(f"\n[{now()}] "+subprocess.list2cmdline(command)+"\n")
        f.flush()
        proc=subprocess.Popen(command,cwd=ROOT,stdin=subprocess.DEVNULL,stdout=f,
                              stderr=subprocess.STDOUT,creationflags=NO_WINDOW)
        data=existing(lock)
        save(lock,dict(data,child_pid=proc.pid))
        try:
            marker = job_cancel_file()
            if marker is None:
                code = proc.wait(timeout=3600)
            else:
                deadline = monotonic() + 3600
                while True:
                    if marker.is_file():
                        raise KeyboardInterrupt
                    remaining = deadline - monotonic()
                    if remaining <= 0:
                        raise subprocess.TimeoutExpired(command, 3600)
                    try:
                        code = proc.wait(timeout=min(.25, remaining))
                        break
                    except subprocess.TimeoutExpired:
                        pass
        except (KeyboardInterrupt, subprocess.TimeoutExpired):
            proc.kill()
            proc.wait(timeout=15)
            raise
        finally:
            if proc.poll() is not None:
                save(lock,dict(data,child_pid=None))
        f.write(f"[{now()}] exit {code}, {perf_counter()-start:.3f} seconds\n")
    if code:
        raise RuntimeError(f"Local tool failed with exit {code}. See {log}.")
    return round(perf_counter()-start,3)


@contextmanager
def gpu_samples(path):
    samples=[]
    try:
        nvidia = executable("nvidia-smi")
    except ValueError:
        yield samples
        return
    done=threading.Event()
    def sample():
        command=[nvidia,"--query-gpu=memory.used","--format=csv,noheader,nounits","-i","0"]
        while not done.is_set():
            try:
                result=subprocess.check_output(command,timeout=3,creationflags=NO_WINDOW,text=True,stderr=subprocess.DEVNULL)
                samples.append((now(),int(result.strip())))
            except (OSError,ValueError,subprocess.SubprocessError):
                pass
            done.wait(.8)
    worker=threading.Thread(target=sample,daemon=True)
    worker.start()
    try:
        yield samples
    finally:
        done.set()
        worker.join(4)
        with path.open("w",encoding="utf-8",newline="") as f:
            w=csv.writer(f)
            w.writerow(["utc","nvidia_device_mib"])
            w.writerows(samples)


def tool_versions():
    return {name:output([path,flag]).splitlines()[0] for name,path,flag in (
        ("blender",BLENDER,"--version"),("ffmpeg",FFMPEG,"-version"),("ffprobe",FFPROBE,"-version"))}


def source_digest(paths):
    return identity({str(p.relative_to(ROOT)):sha_file(p) for p in paths})


def authored_plan(prepared,composition_name,profile_name,versions):
    doc=prepared["document"]
    require(composition_name in prepared["compositions"],"composition",f"unknown composition {composition_name!r}")
    require(profile_name in doc["profiles"],"profile",f"unknown profile {profile_name!r}")
    layout=prepared["compositions"][composition_name]
    profile=doc["profiles"][profile_name]
    width=profile["long_edge"]
    short=width*9//16
    size=[width,short] if layout["aspect"]=="16:9" else [short,width]
    engine=source_digest([ROOT/"production.schema.json", ROOT/"engine"/"blender_build.py",
                          *sorted((ROOT/"engine"/"library").glob("*.py"))])
    used_materials={n["material"] for n in prepared["nodes"].values() if n.get("material")}
    used_materials.update(f["tube_material"] for f in doc.get("flows",{}).values() if f.get("tube_material"))
    materials={name:prepared["materials"][name] for name in used_materials}
    plan={"compiled_format":"stickloom_3d_compiled_v1","id":doc["id"],"composition_id":composition_name,
          "composition":layout,"timeline":doc["timeline"],"size":size,"samples":profile["samples"],
          "studio":doc["studio"],"nodes":prepared["nodes"],"materials":materials,"flows":doc.get("flows",{})}
    shadow={key:profile[key] for key in ("shadow_rays","shadow_steps") if key in profile}
    if shadow:
        plan["shadows"]=shadow
    plan["fingerprint"]=identity({"visual":plan,"engine":engine,"blender":versions["blender"]})
    return plan,profile


def cache_scene(plan,work,lock,stats,render_now=False):
    scene, stamp=work/"scene.blend",work/"scene-receipt.json"
    record=cache_record(stamp)
    if (scene.is_file() and record.get("fingerprint")==plan["fingerprint"]
            and record.get("scene_sha256")==sha_file(scene)):
        stats["scene_reused"]=True
        return scene
    if (work/"frames").is_dir():
        old=work/("frames-unverified-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f"))
        (work/"frames").rename(old)
    stats["scene_reused"]=False
    save(work/"compiled.json",plan)
    candidate=work/"building.blend"
    candidate.unlink(missing_ok=True)
    command = [BLENDER, "-b", "--factory-startup", "--disable-autoexec", "-t", 4, "--python-exit-code", 7,
               "-P", ROOT/"engine"/"blender_build.py", "--", work/"compiled.json", candidate]
    frames = work / "frames"
    if render_now:
        frames.mkdir(exist_ok=True)
        command += ["--render-to", frames]
    verified_scene = False
    try:
        if render_now:
            with gpu_samples(work/"gpu.csv") as samples:
                stats["build_and_render_seconds"] = call(command, work/"compile-render.log", lock)
            stats["peak_sampled_device_mib"] = max((mib for _, mib in samples), default=None)
        else:
            stats["scene_seconds"] = call(command, work/"compile.log", lock)
    finally:
        # Blender writes an editable scene before emitting any frames. A
        # cancelled render can therefore retain complete frames it has emitted.
        if candidate.is_file():
            candidate.replace(scene)
            verified_scene = True
            save(stamp, {"fingerprint": plan["fingerprint"], "scene_sha256": sha_file(scene)})
            if render_now:
                verified = {}
                for frame in range(1, plan["timeline"]["frames"] + 1):
                    path = frames / f"frame-{frame:04}.png"
                    if png(path, plan["size"]):
                        verified[str(frame)] = sha_file(path)
                save(frames/"frames-receipt.json", {"fingerprint": plan["fingerprint"], "sha256": verified})
                stats["new_fused_frames"] = len(verified)
    require(verified_scene,"compile","Blender did not save an editable scene")
    return scene


def png(path,size):
    try:
        with Image.open(path) as im:
            if im.format!="PNG" or list(im.size)!=size:
                return False
            im.verify()
        return True
    except (OSError,ValueError,SyntaxError):
        return False


def spans(numbers):
    for _,pairs in itertools.groupby(enumerate(numbers),lambda p:p[1]-p[0]):
        values=[n for _,n in pairs]
        yield values[0],values[-1]


def render(scene,work,plan,lock,stats):
    frames=work/"frames"
    frames.mkdir(exist_ok=True)
    count=plan["timeline"]["frames"]
    size=plan["size"]
    scan=perf_counter()
    receipt_path=frames/"frames-receipt.json"
    receipt=cache_record(receipt_path)
    previous = (receipt["sha256"] if receipt.get("fingerprint") == plan["fingerprint"]
                and isinstance(receipt.get("sha256"), dict) else {})
    hashes={}
    missing=[]
    for i in range(1,count+1):
        path=frames/f"frame-{i:04}.png"
        if png(path,size):
            digest=sha_file(path)
            if previous.get(str(i))==digest:
                hashes[str(i)]=digest
                continue
        missing.append(i)
    stats["frame_validation_seconds"]=round(perf_counter()-scan,3)
    fused = stats.get("new_fused_frames", 0)
    stats["reused_frames"] = count - len(missing) - fused
    stats["rendered_frames"] = len(missing) + fused
    if not missing:
        stats["render_seconds"]=0
        if not previous:
            save(receipt_path,{"fingerprint":plan["fingerprint"],"sha256":hashes})
        return frames
    for frame in missing:
        (frames / f"frame-{frame:04}.png").unlink(missing_ok=True)
    log=work/"render.log"
    start=perf_counter()
    with gpu_samples(work/"gpu.csv") as samples:
        for a,b in spans(missing):
            try:
                call([BLENDER,"-b","--factory-startup","--disable-autoexec",scene,"-t",4,"-o",str(frames/"frame-")+"####",
                      "-s",a,"-e",b,"-a"],log,lock)
            finally:
                for frame in range(a, b + 1):
                    path = frames / f"frame-{frame:04}.png"
                    if png(path, size):
                        hashes[str(frame)] = sha_file(path)
                save(receipt_path, {"fingerprint": plan["fingerprint"], "sha256": hashes})
            require(all(str(frame) in hashes for frame in range(a, b + 1)), "render", "a frame is missing or damaged")
    elapsed=perf_counter()-start
    stats["render_seconds"]=round(elapsed,3)
    stats["render_frames_per_second"]=round(len(missing)/elapsed,3)
    stats["peak_sampled_device_mib"]=max((v for _,v in samples),default=None)
    save(receipt_path,{"fingerprint":plan["fingerprint"],"sha256":hashes})
    return frames


def film_probe(path,plan,expect_audio):
    meta=json.loads(output([FFPROBE,"-v","error","-show_streams","-show_format","-of","json",path]))
    streams=meta["streams"]
    v=next((s for s in streams if s["codec_type"]=="video"),{})
    a=next((s for s in streams if s["codec_type"]=="audio"),{})
    fps,count=plan["timeline"]["fps"],plan["timeline"]["frames"]
    require([v.get("width"),v.get("height")]==plan["size"] and int(v.get("nb_frames",0))==count,
            "verification","video dimensions or frame count mismatch")
    require(v["codec_name"]=="h264" and v["pix_fmt"]=="yuv420p" and v["r_frame_rate"]==f"{fps}/1",
            "verification","unexpected video codec or frame rate")
    require(abs(float(v["duration"])-count/fps)<.001,"verification","unexpected duration")
    require(bool(a)==expect_audio and (not a or (a["codec_name"]=="aac" and abs(float(a["duration"])-count/fps)<=1/fps)),
            "verification","unexpected audio stream or duration")
    return meta


def review_images(target,frames,plan):
    layout=plan["composition"]
    w,h=plan["size"]
    poster=frames/f"frame-{layout.get('poster',layout['shots'][0].get('sample',1)):04}.png"
    shutil.copyfile(poster,target/"poster.png")
    shots=layout["shots"]
    width=min(390,w)
    height=round(width*h/w)
    columns=min(3,len(shots))
    lines=(len(shots)+columns-1)//columns
    sheet=Image.new("RGB",(columns*(width+12)+12,lines*(height+33)+12),"#17232b")
    draw=ImageDraw.Draw(sheet)
    for i,s in enumerate(shots):
        frame=s.get("sample",s["start"])
        x,y=12+i%columns*(width+12),12+i//columns*(height+33)
        with Image.open(frames/f"frame-{frame:04}.png") as im:
            sheet.paste(im.resize((width,height),Image.Resampling.LANCZOS),(x,y))
        draw.text((x,y+height+6),f"{frame:04}  {s['title']}",fill="#e7ede8")
    sheet.save(target/"contact.png")


def finish(prepared,plan,profile,frames,work,versions,lock,stats,models):
    doc=prepared["document"]
    audio=doc.get("audio",{})
    enable=profile.get("narration",True)
    use_models=enable and audio.get("voice")=="puck" and bool(audio.get("cues"))
    require(not use_models or models is not None,"audio","select --models for Puck narration")
    model_hashes=(MODEL_HASHES, check_model(models)[1]) if use_models else None
    signature=identity({"picture":plan["fingerprint"],"audio":audio,"voice_models":model_hashes,
        "media":{k:s["sha256"] for k,s in prepared["media"].items()},"profile":profile,
        "ffmpeg":versions["ffmpeg"],"finish":source_digest([Path(__file__),ROOT/"engine"/"finishing.py"])})
    target=work/"delivery"/signature
    target.mkdir(parents=True,exist_ok=True)
    movie=target/"preview.mp4"
    # Verified restored/cacheable frames are assembled again when any frame was rendered.
    required_files = ("preview.mp4", "poster.png", "contact.png", "captions.vtt", "captions.srt",
                      "transcript.txt", "probe.json")
    old=cache_record(target/"media-receipt.json")
    cached = (stats["rendered_frames"] == 0 and type(old.get("audio")) is bool
              and isinstance(old.get("files"), dict) and set(old["files"]) == set(required_files)
              and all((target / name).is_file() and sha_file(target / name) == old["files"][name]
                      for name in required_files))
    stats["encoded_reused"]=bool(cached)
    if not cached:
        at=perf_counter()
        speech_cache = os.getenv("STICKLOOM_JOB_SPEECH_CACHE")
        track = mix_audio(target, doc, prepared["media"], enable, models,
                          Path(speech_cache) if speech_cache else None)
        stats["audio_seconds"]=round(perf_counter()-at,3)
        pending=target/"encoding.mp4"
        fps,count=plan["timeline"]["fps"],plan["timeline"]["frames"]
        cmd=[FFMPEG,"-nostdin","-hide_banner","-loglevel","warning","-y","-framerate",fps,"-start_number",1,
            "-i",frames/"frame-%04d.png"]
        if track:
            cmd+=["-i",track,"-map","0:v:0","-map","1:a:0","-c:a","aac","-b:a","160k"]
        else:
            cmd+=["-map","0:v:0","-an"]
        cmd+=["-t",f"{count/fps:.9f}","-c:v","libx264","-threads",4,"-preset","fast","-crf",profile.get("crf",18),
              "-pix_fmt","yuv420p","-color_primaries","bt709","-color_trc","bt709","-colorspace","bt709",
              "-movflags","+faststart",pending]
        stats["encode_seconds"]=call(cmd,target/"finishing.log",lock)
        at=perf_counter()
        meta=film_probe(pending,plan,bool(track))
        call([FFMPEG,"-v","error","-xerror","-i",pending,"-f","null","-"],target/"finishing.log",lock)
        pending.replace(movie)
        review_images(target,frames,plan)
        stats["verification_seconds"]=round(perf_counter()-at,3)
        save(target/"probe.json",meta)
        save(target/"media-receipt.json",{"audio":bool(track),"files":{p:sha_file(target/p) for p in required_files}})
    else:
        film_probe(movie,plan,old["audio"])
    return target


def package(prepared, target, work, report):
    pending = target / "delivery.pending.zip"
    dest = target / "delivery.zip"
    stamp = target / "delivery-receipt.json"
    original = json.dumps(prepared["document"], ensure_ascii=False, indent=2).encode("utf-8")
    paths = [(name, work / name) for name in ("scene.blend", "scene-receipt.json")]
    paths.extend((name, target / name)
                 for name in ("preview.mp4", "poster.png", "contact.png", "captions.vtt",
                              "captions.srt", "transcript.txt", "probe.json", "mix.wav")
                 if (target / name).is_file())
    paths.extend(("production/" + name, Path(line["path"])) for name, line in prepared["media"].items())
    checksums = {name: sha_file(path) for name, path in paths}
    checksums["production/production.json"] = hashlib.sha256(original).hexdigest()
    for name, line in prepared["media"].items():
        require(checksums["production/" + name] == line["sha256"], "package", "source WAV changed after validation")
    fingerprint = identity({"content": checksums, "archive_layout": 1})
    prior = cache_record(stamp)
    if (prior.get("fingerprint") == fingerprint and dest.is_file()
            and sha_file(dest) == prior.get("archive_sha256")):
        report["package_reused"] = True
        return dest
    with ZipFile(pending, "w", ZIP_DEFLATED, compresslevel=4) as archive:
        archive.writestr("production/production.json", original)
        for name, path in paths:
            archive.write(path, name)
        archive.writestr("checksums.json", json.dumps(checksums, indent=2))
    with ZipFile(pending) as archive:
        for name, digest in checksums.items():
            with archive.open(name) as member:
                require(hashlib.file_digest(member, "sha256").hexdigest() == digest,
                        "package", f"packaged entry changed: {name}")
    pending.replace(dest)
    save(stamp, {"fingerprint": fingerprint, "archive_sha256": sha_file(dest)})
    report["package_reused"] = False
    return dest


def job(prepared,args,versions,lock,validation_seconds):
    stats={"id":prepared["document"]["id"],"started_utc":now(),"validation_seconds":validation_seconds,
           "composition":args.composition,"profile":args.profile}
    start=perf_counter()
    plan,profile=authored_plan(prepared,args.composition,args.profile,versions)
    jobdir=args.output/stats["id"]/args.composition/args.profile
    work=jobdir/plan["fingerprint"]
    work.mkdir(parents=True,exist_ok=True)
    stats.update(fingerprint=plan["fingerprint"],resolution=plan["size"],**plan["timeline"])
    save(jobdir/"latest.json",dict(stats,state="running"))
    try:
        blend=cache_scene(plan,work,lock,stats,args.command=="run" and not args.separate_render)
        stats["scene"]=str(blend.relative_to(args.output))
        if args.command=="run":
            frames=render(blend,work,plan,lock,stats)
            target=finish(prepared,plan,profile,frames,work,versions,lock,stats,args.models)
            stats["movie"]=str((target/"preview.mp4").relative_to(args.output))
            package_start=perf_counter()
            dest=package(prepared,target,work,stats)
            stats["package"]=str(dest.relative_to(args.output))
            stats["package_seconds"]=round(perf_counter()-package_start,3)
        stats["state"]="complete"
    except KeyboardInterrupt:
        stats.update(state="interrupted",error="local operator interrupted the job")
        raise
    except Exception as error:
        stats.update(state="failed",error=str(error))
        (work/"failure.log").write_text(traceback.format_exc(),encoding="utf-8")
    finally:
        stats.update(finished_utc=now(),wall_seconds=round(perf_counter()-start+validation_seconds,3))
        save(jobdir/"latest.json",stats)
        with (jobdir/"attempts.jsonl").open("a",encoding="utf-8") as history:
            history.write(json.dumps(stats,ensure_ascii=False)+"\n")
    return stats


def main(argv=None):
    global BLENDER, FFMPEG, FFPROBE
    p=argparse.ArgumentParser(prog="stickloom 3d", description=__doc__)
    p.add_argument("--output",type=Path,default=Path("stickloom-3d-output"))
    p.add_argument("--separate-render",action="store_true",help="use separate Blender processes for building and cold rendering")
    p.add_argument("--allow-media",action="store_true",help="allow local project-relative WAV files")
    p.add_argument("--models",type=Path,help="directory with the published Kokoro model-files-v1.1")
    p.add_argument("command",choices=("validate","compile","run","unlock"))
    p.add_argument("packages",type=Path,nargs="*")
    p.add_argument("--composition",default="landscape")
    p.add_argument("--profile",default="preview")
    args=p.parse_args(argv)
    args.output=args.output.resolve()
    if args.command=="unlock":
        try:
            unlock(args.output)
            return 0
        except (ContractError,OSError) as error:
            print(error,file=sys.stderr)
            return 1
    if not args.packages:
        p.error("provide one or more production JSON paths or package directories")
    from contextlib import nullcontext
    hold=nullcontext(None) if args.command=="validate" else queue_lock(args.output)
    results=[]
    used_ids=set()
    try:
        with hold as lock:
            versions=None
            if args.command!="validate":
                BLENDER, FFMPEG, FFPROBE = (executable(name) for name in ("blender", "ffmpeg", "ffprobe"))
                versions=tool_versions()
            serial=perf_counter()
            for path in args.packages:
                start=perf_counter()
                path=path.resolve()
                try:
                    ready=load_input(path,args.allow_media)
                    ident=ready["document"]["id"]
                    require(ident not in used_ids,str(path),"duplicate production id in this invocation")
                    used_ids.add(ident)
                    elapsed=round(perf_counter()-start,3)
                    if args.command=="validate":
                        result=dict(id=ident,state="valid",objects=len(ready["nodes"]),layouts=list(ready["compositions"]),validation_seconds=elapsed)
                    else:
                        print(ident,"starting",args.command,flush=True)
                        result=job(ready,args,versions,lock,elapsed)
                except (ContractError,OSError,ValueError,subprocess.SubprocessError) as error:
                    result={"state":"failed","input":str(path),"error":str(error)}
                results.append(result)
                print(json.dumps(result,ensure_ascii=True),flush=True)
            if lock:
                name=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")
                save(args.output/f"queue-{name}.json",dict(command=args.command,tool_versions=versions,
                    seconds=round(perf_counter()-serial,3),jobs=results))
    except (ValueError,OSError,subprocess.SubprocessError) as error:
        print(error,file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Queue stopped. Completed frames are available for recovery.",file=sys.stderr)
        return 130
    return 1 if any(r["state"]=="failed" for r in results) else 0


if __name__=="__main__":
    sys.exit(main())
