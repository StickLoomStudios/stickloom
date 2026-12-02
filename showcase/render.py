"""Render complete or shortened StickLoom showcase productions and prepare delivery files."""
import argparse
from copy import deepcopy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from time import perf_counter

from stickloom.media import executable, run, sha256

from make_projects import SHOWCASES, write


def sample_project(doc):
    sample = deepcopy(doc)
    if sample["format"] != "stickloom_3d_v1":
        for scene in sample["scenes"]:
            scene["duration_frames"] = 21
        return sample
    old = sample["timeline"]["frames"]
    frames = 90

    def at(frame):
        return 1 + round((frame - 1) * (frames-1)/(old-1))

    sample["timeline"]["frames"] = frames
    sample.pop("audio", None)
    for layout in sample["compositions"].values():
        layout["poster"] = at(layout["poster"])
        for shot in layout["shots"]:
            shot["start"], shot["sample"] = at(shot["start"]), at(shot["sample"])
        for label in layout.get("annotations", []):
            if "range" in label:
                limits = label["range"]
                limits["start"], limits["end"] = at(limits["start"]), at(limits["end"])
    for track in sample["tracks"]:
        for point in track["keys"]:
            point["frame"] = at(point["frame"])
    for flow in sample.get("flows", {}).values():
        flow["start"], flow["end"] = at(flow["start"]), at(flow["end"])
        flow["travel_frames"] = max(8, at(flow["travel_frames"]))
    return sample


def call(command, log, timeout=1800):
    begin = perf_counter()
    process = subprocess.run([sys.executable, "-m", "stickloom.cli", *command], capture_output=True,
                             encoding="utf-8", timeout=timeout)
    log.write_text(process.stdout + process.stderr, encoding="utf-8")
    if process.returncode:
        raise ValueError(process.stderr or process.stdout)
    return process.stdout, perf_counter() - begin


def review(media, result, seconds):
    from PIL import Image
    ffmpeg, probe = executable("ffmpeg"), executable("ffprobe")
    run([ffmpeg,"-v","error","-nostdin","-xerror","-i",media,"-f","null","-"],180)
    details = json.loads(run([probe,"-v","error","-show_streams","-show_format","-of","json",media]))
    details["format"]["filename"] = "film.mp4"
    # Review samples span the entire delivered picture.
    samples = result / "samples"
    samples.mkdir()
    thumbnails = []
    for i in range(6):
        shot = samples / f"sample-{i+1}.png"
        run([ffmpeg,"-nostdin","-v","error","-ss",f"{seconds*(i+.5)/6:.6f}","-i",media,
             "-vf","scale=288:-2","-frames:v","1",shot])
        thumbnails.append(shot)
    with Image.open(thumbnails[0]) as first:
        w,h = first.size
    tile = Image.new("RGB",(w*3+28,h*2+22),"#162221")
    for i, shot in enumerate(thumbnails):
        with Image.open(shot) as image:
            tile.paste(image,(8+i%3*(w+6),8+i//3*(h+6)))
    tile.save(result/"contact.png")
    run([ffmpeg,"-nostdin","-v","error","-y","-ss",f"{seconds*.44:.2f}","-i",media,
         "-frames:v","1",result/"poster.webp"])
    run([ffmpeg,"-nostdin","-v","error","-y","-ss",f"{seconds*.36:.2f}","-i",media,
         "-t",str(min(6,seconds*.48)),"-vf","fps=12,scale=480:-2","-c:v","libwebp_anim",
         "-quality","71","-loop","0","-an",result/"preview.webp"])
    return details


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("projects", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--select", choices=SHOWCASES, action="append")
    parser.add_argument("--models", type=Path)
    parser.add_argument("--draft", action="store_true")
    parser.add_argument("--aspect", choices=("landscape","portrait"), default="landscape")
    args = parser.parse_args()
    if not args.draft and not args.models:
        parser.error("Supply --models for the narrated release renders.")
    root, output = args.projects.resolve(), args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    ffmpeg = executable("ffmpeg")
    for name in args.select or SHOWCASES:
        source = root/name
        target = output/name
        target.mkdir()
        orientation = "horizontal" if args.aspect == "landscape" else "vertical"
        models = ["--models",args.models.resolve()] if args.models and not args.draft else []
        profile = "preview" if args.draft else "showcase"
        if name == "meet-stickloom":
            if args.draft:
                cuts = target/"cuts"
                cuts.mkdir()
                for part in source.glob("*.json"):
                    doc = json.loads(part.read_bytes())
                    if doc["format"] != "stickloom_montage_v1":
                        write(cuts/part.name, sample_project(doc))
                manifest = cuts / f"{args.aspect}-draft.json"
                shutil.copyfile(source / manifest.name, manifest)
            else:
                manifest = source / f"{args.aspect}-release.json"
            result = target/"engine"
            stdout, elapsed = call(["mix",manifest,result,*models],target/"render.log")
            view = json.loads(stdout)
            media = result/"film.mp4"
        else:
            doc = json.loads((source/"project.json").read_bytes())
            project = source/"project.json"
            if args.draft:
                project = target/"short-preview.json"
                write(project,sample_project(doc))
            engine = target/"engine"
            if doc["format"] == "stickloom_3d_v1":
                stdout, elapsed = call(["3d","--output",engine,"--composition",args.aspect,"--profile",profile,
                                        *models,"run",project],target/"render.log")
                view = [json.loads(line) for line in stdout.splitlines() if line.startswith("{")][-1]
                media = engine/view["movie"]
                result = media.parent
            else:
                stdout,elapsed = call(["render",project,engine,"--orientation",orientation,"--resolution",
                                       "360p" if args.draft else "720p",*models],target/"render.log")
                view = json.loads(stdout)
                result = engine
                media = result/"film.mp4"
        shutil.copyfile(media,target/"film.mp4")
        if (result/"captions.vtt").is_file():
            shutil.copyfile(result/"captions.vtt",target/"captions.vtt")
        seconds = float(json.loads(run([executable("ffprobe"),"-v","error","-show_format","-of","json",media]))
                        ["format"]["duration"])
        metadata = review(media,target,seconds)
        write(target/"receipt.json",{"source":name,"aspect":args.aspect,"production_seconds":seconds,
                                     "wall_seconds":elapsed,"draft":args.draft,"sha256":sha256(media),
                                     "system":os.name,"logical_cpus":os.cpu_count(),
                                     "ffmpeg":run([ffmpeg,"-version"]).decode(errors="replace").splitlines()[0],
                                     "renderer_receipt":view,"media":metadata})
        print(name,args.aspect,round(seconds,2),f"verified in {elapsed:.2f} s",flush=True)


if __name__ == "__main__":
    main()
