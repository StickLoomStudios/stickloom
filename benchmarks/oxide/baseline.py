"""Capture comparable RC3 measurements without changing or importing the rendered runtime."""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
from datetime import datetime, timezone
from hashlib import file_digest
import json
import os
from pathlib import Path
import re
import shutil
from statistics import mean, median
import subprocess
import sys
from threading import Event, Thread
from time import perf_counter, sleep
from urllib.request import Request, urlopen


CASES = ("A","B","C","D","E","F","G","H","I","J","K")
PROJECTS = {
    "A":("Rail marker","rail-marker.json",450,(1280,720),"720p",False),
    "B":("Lantern current","lantern-current.json",399,(1280,720),"720p",False),
    "C":("Save Me a Seat - Keeper and spring","cinematic/excerpt.json",435,(1920,1080),"1080p",False),
    "D":("Two-minute illustration","illustrated-120s.json",3600,(1280,720),"720p",False),
    "E":("Narrated educational sketch","education-30s.json",900,(720,1280),"720p",True),
    "F":("Estuary studies - scene five revision","estuary-edited.json",600,(1280,720),"720p",True),
    "G":("Estuary studies - unchanged export","estuary-edited.json",600,(1280,720),"720p",True),
    "H":("Cutaway drive assembly","mechanical-30s.json",900,(1280,720),"720p",False),
    "K":("Save Me a Seat - illustrated storytelling","storytelling-1080p.json",630,(1920,1080),"1080p",False),
}
BATCH = ("rail-marker.json","lantern-current.json","illustrated-15s.json","full-canvas-reference.json","native-reference.json")
INTERVAL = .50


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def save(path, value):
    temporary = path.with_suffix(path.suffix+".tmp")
    temporary.write_text(json.dumps(value, indent=2, ensure_ascii=False)+"\n", encoding="utf-8")
    temporary.replace(path)


def digest(path):
    with path.open("rb") as file:
        return file_digest(file,"sha256").hexdigest()


def tool(name, folder):
    path = folder / (name+".exe")
    if not path.is_file():
        raise FileNotFoundError(path)
    return path


def process_counters(process):
    with process.oneshot():
        cpu = process.cpu_times()
        memory = process.memory_info()
        io = process.io_counters()
    return cpu.user + cpu.system, memory.rss, io.read_bytes, io.write_bytes


class Sampler:
    """Measure one runtime process tree and clearly labeled whole-host counters."""
    def __init__(self, psutil, root, folder, start, phase, snapshot=None):
        self.psutil = psutil
        self.root = psutil.Process(root.pid)
        self.folder = folder
        self.start = start
        self.phase = phase
        self.snapshot = snapshot
        self.stop_event = Event()
        self.counters = {}
        self.gpu = {}
        self.rows = []
        self.gpu_rows = []
        self.gpu_reader = None
        self.worker = Thread(target=self.poll,daemon=True)

    def read_gpu(self):
        for line in self.gpu_reader.stdout:
            try:
                util, used, total = next(csv.reader([line],skipinitialspace=True))
                row = {"gpu_util_pct_device":float(util),"vram_mib_device":int(used),"vram_total_mib":int(total),
                       "gpu_sample_elapsed_s":round(perf_counter()-self.start,6),"gpu_utc":now()}
            except (ValueError,StopIteration):
                continue
            self.gpu = row
            self.gpu_rows.append(row)

    def __enter__(self):
        smi = shutil.which("nvidia-smi")
        if smi:
            self.gpu_reader = subprocess.Popen([smi,"--query-gpu=utilization.gpu,memory.used,memory.total",
                                               "--format=csv,noheader,nounits","--loop-ms=1000"],
                                               text=True,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
                                               stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            self.gpu_thread = Thread(target=self.read_gpu,daemon=True)
            self.gpu_thread.start()
        self.worker.start()
        return self

    def __exit__(self, *_):
        self.stop_event.set()
        self.worker.join()
        if self.gpu_reader:
            self.gpu_reader.terminate()
            self.gpu_reader.wait(timeout=5)
            self.gpu_thread.join(timeout=2)
            self.gpu_reader.stdout.close()
        save(self.folder/"gpu.json",self.gpu_rows)

    def poll(self):
        p = self.psutil
        p.cpu_percent()
        prior_clock = self.start
        prior_cpu = 0.0
        phase_change = None
        with (self.folder/"telemetry.jsonl").open("w", encoding="utf-8", buffering=1) as log:
            while not self.stop_event.is_set():
                sampled = perf_counter()
                workers = [self.root]
                try:
                    workers.extend(self.root.children(recursive=True))
                except p.Error:
                    pass
                mem = 0
                names = {}
                for worker in workers:
                    try:
                        ident = (worker.pid,worker.create_time())
                        cpu,rss,disk_read,disk_write = process_counters(worker)
                        self.counters[ident] = (cpu,disk_read,disk_write)
                        mem += rss
                        names[worker.pid] = worker.name()
                    except p.Error:
                        continue
                total_cpu = sum(x[0] for x in self.counters.values())
                state = None
                try:
                    state = self.phase.read_text(encoding="ascii").strip() or None
                except (OSError,UnicodeError):
                    pass
                battery = p.sensors_battery()
                row = {"utc":now(),"elapsed_s":round(sampled-self.start,6),"stage":state,
                       "power_plugged":battery.power_plugged if battery else None,
                       "host_cpu_pct":p.cpu_percent(),"tree_rss_bytes":mem if names else None,
                       "tree_cpu_pct_of_one_core":round(100*(total_cpu-prior_cpu)/max(sampled-prior_clock,.001),3)
                       if self.rows and names else None,
                       "tree_cpu_seconds_observed":total_cpu,"tree_disk_read_bytes_observed":sum(x[1] for x in self.counters.values()),
                       "tree_disk_write_bytes_observed":sum(x[2] for x in self.counters.values()),
                       "process_names":sorted(names.values()),**self.gpu}
                if state != phase_change:
                    row["stage_changed"] = True
                    if self.snapshot:
                        self.snapshot(stage=state)
                    phase_change = state
                self.rows.append(row)
                log.write(json.dumps(row)+"\n")
                if self.snapshot:
                    self.snapshot(telemetry=row)
                prior_clock,prior_cpu = sampled,total_cpu
                self.stop_event.wait(INTERVAL)

    def summary(self):
        rss = [row["tree_rss_bytes"] for row in self.rows if row["tree_rss_bytes"] is not None]
        clocks = [row["tree_cpu_pct_of_one_core"] for row in self.rows if row["tree_cpu_pct_of_one_core"] is not None]
        return {"interval_target_s":INTERVAL,"sample_count":len(self.rows),"gpu_sample_count":len(self.gpu_rows),
                "peak_sampled_tree_rss_bytes":max(rss) if rss else None,
                "mean_sampled_tree_rss_bytes":round(mean(rss)) if rss else None,
                "mean_sampled_tree_cpu_pct_of_one_core":mean(clocks) if clocks else None,
                "peak_sampled_device_vram_mib":max((r["vram_mib_device"] for r in self.gpu_rows),default=None),
                "power_samples":{str(key):sum(row["power_plugged"] is key for row in self.rows)
                                 for key in (True,False,None)},
                "tree_cpu_seconds_observed":self.rows[-1]["tree_cpu_seconds_observed"] if self.rows else None,
                "tree_disk_read_bytes_observed":self.rows[-1]["tree_disk_read_bytes_observed"] if self.rows else None,
                "tree_disk_write_bytes_observed":self.rows[-1]["tree_disk_write_bytes_observed"] if self.rows else None}


def media_info(ffmpeg, ffprobe, file, expected, size, narrated):
    streams = json.loads(subprocess.check_output([ffprobe,"-v","error","-count_frames","-show_streams","-of","json",file],
                                                 timeout=240))["streams"]
    video = next(stream for stream in streams if stream["codec_type"] == "video")
    audio = next((stream for stream in streams if stream["codec_type"] == "audio"),None)
    frames = int(video["nb_read_frames"])
    dimensions = (video["width"],video["height"])
    rate = video["avg_frame_rate"]
    if (expected is not None and frames != expected) or (size is not None and dimensions != size) or rate != "30/1":
        raise ValueError(f"Unexpected delivered picture for {file.name}: {frames}, {dimensions}, {rate}")
    if narrated != bool(audio) or abs(float(video["duration"])-frames/30) > .005:
        raise ValueError(f"Unexpected stream timing for {file.name}")
    if audio and abs(float(audio["duration"])-frames/30) > .06:
        raise ValueError(f"Narration duration does not match {file.name}.")
    command = [ffmpeg,"-nostdin","-v","error","-xerror","-threads","1","-i",file,"-map","0:v:0",
               "-pix_fmt","yuv420p"]
    if audio:
        command += ["-map","0:a:0","-c:a","pcm_s16le"]
    checksums = subprocess.check_output(command+["-f","streamhash","-hash","sha256","-"],text=True,timeout=300)
    captions = file.parent/"captions.vtt"
    if not captions.is_file():
        raise ValueError(f"Missing captions sidecar for {file.name}")
    cue_count = captions.read_text(encoding="utf-8-sig").count(" --> ")
    if narrated and not cue_count:
        raise ValueError(f"Missing narrated captions for {file.name}")
    return {"path":str(file),"frames":frames,"resolution":dimensions,"fps":rate,"decoded_hashes":checksums.splitlines(),
            "sha256":digest(file),"bytes":file.stat().st_size,"audio":bool(audio),"caption_cues":cue_count,
            "captions_sha256":digest(captions),"full_decode":True}


class Suite:
    def __init__(self, media, output, python=None, native_svg=None, studio_server=None):
        if python is None and (native_svg is not None or studio_server is not None):
            raise ValueError("Supply the isolated candidate Python for native comparisons.")
        self.media = media
        self.out = output
        self.runtime = media/"01-baseline"
        self.projects = media/"05-project-fixtures"
        self.py = tool("python",self.runtime/"runtime/python") if python is None else python.resolve(strict=True)
        bin_ = self.runtime/"runtime/media/bin"
        self.ffmpeg,self.ffprobe = [tool(name,bin_) for name in ("ffmpeg","ffprobe")]
        self.blender = tool("blender",self.runtime/"extras/blender")
        self.models = self.runtime/"extras/kokoro"
        deps = media/"08-recording-tools/telemetry-deps"
        sys.path.insert(0,str(deps))
        import psutil
        self.psutil = psutil
        self.battery = psutil.sensors_battery()
        self.env = {**os.environ,"PYTHONUTF8":"1","PYTHONNOUSERSITE":"1",
                    "STICKLOOM_FFMPEG":str(self.ffmpeg),"STICKLOOM_FFPROBE":str(self.ffprobe),
                    "STICKLOOM_BLENDER":str(self.blender)}
        self.configuration_binaries = {}
        for key, binary in (("STICKLOOM_RASTER_NATIVE",native_svg),("STICKLOOM_STUDIO_NATIVE",studio_server)):
            self.env.pop(key,None)
            if binary is not None:
                binary = binary.resolve(strict=True)
                self.env[key] = str(binary)
                self.configuration_binaries[key] = {"name":binary.name,"sha256":digest(binary)}
        self.env["STICKLOOM_RASTER_MODE"] = "auto"
        self.version = subprocess.check_output([self.py,"-I","-B","-c",
            'from importlib.metadata import version; print(version("stickloom"))'],text=True,timeout=20).strip()
        self.label = ("Hybrid native SVG and Laravel Rust Studio" if native_svg and studio_server
                      else "Native SVG with compatibility Studio" if native_svg
                      else "Laravel Rust Studio with qualified renderer" if studio_server
                      else "Qualified Python-powered render path")

    def command(self, *args):
        return [self.py,"-I","-B","-m","stickloom.cli",*args]

    def run(self, folder, command, startup=False, snapshot=None):
        folder.mkdir(parents=True,exist_ok=False)
        phase = folder/"phase"
        environment = {**self.env,"STICKLOOM_JOB_PROGRESS_FILE":str(phase),
                       "BLENDER_USER_CONFIG":str(folder/"blender-user"),
                       "BLENDER_USER_SCRIPTS":str(folder/"blender-user-scripts"),
                       "BLENDER_USER_DATAFILES":str(folder/"blender-user-data")}
        receipt = {"started_utc":now(),"command":[str(arg) for arg in command]}
        start = perf_counter()
        if snapshot:
            snapshot(status="rendering",start=start,stage="starting process")
        with (folder/"stdout.log").open("wb",buffering=0) as out,(folder/"stderr.log").open("wb",buffering=0) as error:
            process = subprocess.Popen(command,cwd=folder,env=environment,stdout=out,stderr=error,
                                       stdin=subprocess.DEVNULL,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            save(folder/"running.json",{"pid":process.pid,**receipt})
            try:
                with Sampler(self.psutil,process,folder,start,phase,snapshot) as sampler:
                    if startup:
                        self.studio_check(folder,process,start,receipt,snapshot)
                        seconds = receipt["first_preview_s"]
                    else:
                        status = process.wait(timeout=1800)
                        seconds = perf_counter()-start
                        receipt["exit_code"] = status
                        if status:
                            raise subprocess.CalledProcessError(status,command)
                    if snapshot:
                        snapshot(status="verifying",rendered_seconds=seconds,stage="checking decoded output")
            finally:
                if process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait(timeout=10)
                sampler_summary = sampler.summary() if "sampler" in locals() else {}
                save(folder/"invocation.json",{**receipt,"finished_utc":now(),"seconds":locals().get("seconds"),
                                              "sampler":sampler_summary})
        return json.loads((folder/"invocation.json").read_bytes())

    def studio_check(self,folder,process,start,receipt,snapshot):
        deadline = start + 25
        while perf_counter() < deadline:
            line = (folder/"stdout.log").read_text(encoding="utf-8",errors="replace")
            result = re.search(r"^http://127\.0\.0\.1:\d+$",line,re.M)
            if result:
                break
            if process.poll() is not None:
                raise RuntimeError("Studio exited before listening.")
            sleep(.012)
        else:
            raise TimeoutError("Studio listener did not start.")
        url = result[0]
        receipt["listener_s"] = perf_counter()-start
        if snapshot:
            snapshot(stage="listener ready")
        with urlopen(url+"/",timeout=10) as response:
            assert b"StickLoom" in response.read()
        with urlopen(url+"/api/examples/lantern-current",timeout=10) as response:
            project = response.read().decode("utf-8")
        request = Request(url+"/api/preview",
                          data=json.dumps({"document":project,"orientation":"horizontal","scene":0,"at":.5}).encode(),
                          headers={"Content-Type":"application/json","Origin":url})
        with urlopen(request,timeout=15) as response:
            body = response.read()
        if b"<svg" not in body and b"\\u003csvg" not in body.lower():
            raise ValueError("Studio did not return an actual example preview.")
        receipt["first_preview_s"] = perf_counter()-start
        (folder/"studio-preview.svg").write_bytes(body)
        receipt["exit_code"] = 0

    def project_command(self, case, folder, cache):
        _,name,_,_,res,narrated = PROJECTS[case]
        file = self.projects/name
        destination = folder/"export"
        if case == "C":
            return self.command("mix",file,destination,"--cache",folder/"native-cache")
        if case == "H":
            return self.command("3d","--output",destination,"--composition","landscape","--profile","hd","run",file)
        args = ["render",file,destination,"--resolution",res]
        if case == "E":
            args += ["--orientation","vertical"]
        if narrated:
            args += ["--models",self.models]
        if case in {"F","G"}:
            args += ["--cache",cache]
        return self.command(*args)

    def parsed_receipt(self, folder):
        lines = (folder/"stdout.log").read_text(encoding="utf-8-sig").splitlines()
        if lines and lines[0].strip() == "{":
            return json.loads("\n".join(lines))
        return next(json.loads(x) for x in reversed(lines) if x.startswith("{"))

    def case(self,case,root,snapshot=None):
        folder = root/case
        cache = root/"estuary-cache"
        if case == "I":
            return {"case":case,"status":"verified","invocations":[self.run(folder,self.command(
                "studio","--workspace",folder/"projects","--port","0"),startup=True,snapshot=snapshot)],"media":[]}
        if case == "J":
            folder.mkdir()
            watched = []
            ins = []
            start_utc,start = now(),perf_counter()
            for index,name in enumerate(BATCH,1):
                child = folder/f"job-{index}"
                watched.append((child,name))
                if snapshot:
                    snapshot(project_index=index,stage="dispatch")
                ins.append(self.run(child,self.command("render",self.projects/name,child/"export","--resolution","720p"),
                                    snapshot=snapshot))
            elapsed = perf_counter()-start
            return {"case":case,"status":"verified","started_utc":start_utc,"seconds":elapsed,
                    "invocations":ins,"media":[media_info(self.ffmpeg,self.ffprobe,f/"export/film.mp4",self.parsed_receipt(f)["frames"],(1280,720),False)
                                               for f,_ in watched]}
        if case in {"F","G"} and not cache.exists():
            setup = root/"estuary-seed"
            self.run(setup,self.command("render",self.projects/"estuary-original.json",setup/"export",
                                        "--resolution","720p","--cache",cache,"--models",self.models))
        if case == "G" and not (root/"F/export/film.mp4").is_file():
            warm = root/"estuary-warm-edit"
            self.run(warm,self.project_command("F",warm,cache))
        result = self.run(folder,self.project_command(case,folder,cache),snapshot=snapshot)
        native = self.parsed_receipt(folder)
        video = folder/"export"/(native["movie"] if case == "H" else "film.mp4")
        _,_,expected,size,_,narrated = PROJECTS[case]
        checked = media_info(self.ffmpeg,self.ffprobe,video,expected,size,narrated)
        if case == "F":
            assert (native["reused_picture_scenes"],native["reused_picture_frames"],native["rendered_frames"]) == (9,540,60)
        if case == "G":
            assert native["cache_hit"] is True
        return {"case":case,"status":"verified","seconds":result["seconds"],"invocations":[result],
                "receipt":native,"media":[checked]}

    def run_suite(self, cases, repeats, require_ac=False, resume=False):
        results = []
        if resume:
            host = json.loads((self.out/"host-before.json").read_bytes())
            if (host["stickloom_version"],host["configuration"],host["native_binaries"]) != (
                    self.version,self.label,self.configuration_binaries):
                raise ValueError("The measured installation changed before resuming.")
            results = json.loads((self.out/"results.json").read_bytes())
            expected = list(cases)*repeats
            if len(results) >= len(expected) or [(row["case"],row["status"]) for row in results] != [
                    (key,"verified") for key in expected[:len(results)]]:
                raise ValueError("The saved results do not match an unfinished prefix of this exact run.")
            save(self.out/f"resume-after-{len(results):02}.json",{"utc":now(),"verified_prefix":len(results)})
        else:
            self.out.mkdir(parents=True,exist_ok=False)
            initial = self.psutil.cpu_percent(interval=2.0)
            save(self.out/"host-before.json",{"utc":now(),"mode":"primary","idle_host_cpu_pct":initial,
                 "battery_power_plugged":self.battery.power_plugged if self.battery else None,"psutil":self.psutil.__version__,
                 "stickloom_version":self.version,"configuration":self.label,
                 "native_binaries":self.configuration_binaries})
        existing = len(results)
        for index in range(1,repeats+1):
            round_ = self.out/f"round-{index:02}"
            round_.mkdir(exist_ok=resume)
            for position,key in enumerate(cases):
                if (index-1)*len(cases)+position < existing:
                    continue
                battery = self.psutil.sensors_battery()
                if require_ac and (battery is None or not battery.power_plugged):
                    raise RuntimeError("AC power must be present for this matched run.")
                print(f"START {index} {key}",flush=True)
                result = self.case(key,round_)
                battery = self.psutil.sensors_battery()
                if require_ac and (battery is None or not battery.power_plugged or any(
                        inv["sampler"].get("power_samples",{}).get("False",0) for inv in result["invocations"])):
                    save(round_/key/"different-power-condition.json", result)
                    raise RuntimeError("AC state changed during this case. Retained as separate evidence.")
                (round_/key).mkdir(exist_ok=True)
                save(round_/key/"result.json",result)
                results.append(result)
                save(self.out/"results.json",results)
                print(f"VERIFIED {index} {key} {result.get('seconds',result['invocations'][0]['seconds']):.3f}s",flush=True)
        groups = defaultdict(list)
        for row in results:
            groups[row["case"]].append(row.get("seconds",row["invocations"][0]["seconds"]))
        save(self.out/"summary.json",{k:{"samples_s":v,"median_s":median(v),"range_s":[min(v),max(v)]}
                                      for k,v in groups.items()})


def runtime_options(parser):
    parser.add_argument("--candidate-python",type=Path)
    parser.add_argument("--native-svg",type=Path)
    parser.add_argument("--studio-server",type=Path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("media",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--cases",nargs="+",choices=CASES,default=CASES)
    parser.add_argument("--rounds",type=int,default=3)
    parser.add_argument("--require-ac",action="store_true",help="admit only AC-powered timed cases")
    parser.add_argument("--resume",action="store_true",help="continue after verified rows once the interrupted case is archived")
    runtime_options(parser)
    args = parser.parse_args()
    if args.rounds < 1 or len(set(args.cases)) != len(args.cases):
        parser.error("Choose positive rounds and unique workload labels.")
    suite = Suite(args.media.resolve(strict=True),args.output.resolve(),args.candidate_python,args.native_svg,
                  args.studio_server)
    suite.run_suite(args.cases,args.rounds,args.require_ac,args.resume)


if __name__ == "__main__":
    main()
