"""Render the R2 workload matrix and write results after each completed job."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter, sleep

import psutil

from stickloom.media import executable, run, sha256


def monitor(command, folder, gpu):
    folder.mkdir()
    with (folder/"console.log").open("w", encoding="utf-8") as console, (folder/"gpu.csv").open("w", encoding="utf-8") as gpu_log:
        sampler = subprocess.Popen([gpu, "--query-gpu=memory.used,utilization.gpu",
                                    "--format=csv,noheader,nounits", "--loop-ms=350"],
                                   stdout=gpu_log, stderr=subprocess.DEVNULL) if gpu else None
        start = perf_counter()
        process = subprocess.Popen(command, stdout=console, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
        root = psutil.Process(process.pid)
        rss, counters = [], {}
        try:
            while process.poll() is None:
                used = 0
                try:
                    tree = [root,*root.children(recursive=True)]
                except psutil.NoSuchProcess:
                    break
                for proc in tree:
                    try:
                        with proc.oneshot():
                            used += proc.memory_info().rss
                            cpu = proc.cpu_times()
                            io = proc.io_counters()
                            counters[proc.pid] = (cpu.user + cpu.system, io.read_bytes, io.write_bytes)
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        pass
                rss.append(used)
                sleep(.25)
            code = process.wait(timeout=5)
        finally:
            if sampler:
                sampler.terminate()
                sampler.wait(timeout=5)
        elapsed = perf_counter() - start
    counters = list(counters.values()) or [(0, 0, 0)]
    readings = []
    for line in (folder/"gpu.csv").read_text().splitlines():
        try:
            readings.append(tuple(map(int, line.split(","))))
        except ValueError:
            pass
    result = {"exit_code": code, "total_seconds":elapsed, "peak_sampled_rss_bytes":max(rss, default=0),
              "cpu_sample_seconds":sum(x[0] for x in counters), "process_read_bytes":sum(x[1] for x in counters),
              "process_write_bytes":sum(x[2] for x in counters),
              "device_peak_mib": max((x[0] for x in readings), default=None),
              "device_peak_use_percent": max((x[1] for x in readings), default=None)}
    (folder/"measurements.json").write_text(json.dumps(result,indent=2)+"\n")
    return result


def video_info(probe, movie):
    raw = run([probe,"-v","error","-show_streams","-count_frames","-of","json",movie],240)
    streams = json.loads(raw)["streams"]
    videos = [s for s in streams if s["codec_type"]=="video"]
    assert len(videos) == 1
    stream, = videos
    return {"dimensions":[stream["width"],stream["height"]],"frames":int(stream["nb_read_frames"]),
            "fps":stream["avg_frame_rate"],"duration":float(stream["duration"]),
            "audio":any(s["codec_type"]=="audio" for s in streams), "sha256":sha256(movie)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("projects",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--models",type=Path)
    parser.add_argument("--select", nargs="+")
    args = parser.parse_args()
    root=args.output.resolve()
    projects=args.projects.resolve()
    root.mkdir(exist_ok=True)
    cache=root/"cache"
    cli=[sys.executable,"-B","-m","stickloom.cli"]
    inputs = Path(__file__).resolve().parents[1]/"src/stickloom/examples"
    try:
        gpu=executable("nvidia-smi")
    except ValueError:
        gpu=None
    probe=executable("ffprobe")
    summaries={}
    svg=projects/"illustrated-15s.json"
    learning=projects/"education-30s.json"
    gears=projects/"mechanical-30s.json"
    story=projects/"illustrated-120s.json"
    montage=projects/"mixed-60s.json"
    changes=root/"revised.json"
    edit=json.loads(svg.read_text())
    edit["scenes"][1]["artwork"]["horizontal"]["animations"][0]["keyframes"][-1]["value"] += 100
    changes.write_text(json.dumps(edit),encoding="utf-8")

    def render_2d(project, output, orientation="horizontal", resolution="720p", voiced=False):
        options=["--models", args.models] if voiced and args.models else []
        return [*cli,"render",project,output,"--orientation",orientation,"--resolution",resolution,
                "--cache",cache/"svg",*options]

    cases={}
    for label in ("15s-illustration","15s-repeat","15s-scene-revision"):
        name = changes if label.endswith("revision") else svg
        folder=root/label/"export"
        cases[label]=(render_2d(name, folder),folder/"film.mp4",450, False, (1280,720))
    folder=root/"30s-education"/"export"
    cases["30s-education"]=(render_2d(learning, folder,"vertical","1080p",True),folder/"film.mp4",900, True, (1080,1920))
    folder=cache/"blender"
    cases["30s-gearbox"]=([*cli,"3d","--output",folder,"--profile","hd","run",gears],
                          folder,900,False,(1280,720))
    folder=root/"mixed-60s"/"export"
    cases["mixed-60s"]=([*cli,"mix",montage,folder,"--cache",cache],folder/"film.mp4",1800,False,(1280,720))
    folder=root/"120s-illustration"/"export"
    cases["120s-illustration"]=(render_2d(story,folder),folder/"film.mp4",3600,False,(1280,720))
    for i,name in enumerate(("native-reference","full-canvas-reference","lantern-current","cam-and-follower","cutaway-drive"),1):
        label=f"batch-{i}"
        project=inputs/f"{name}.json"
        folder=root/label/"export"
        if i<4:
            cases[label]=(render_2d(project,folder,resolution="360p"),folder/"film.mp4",None,False,(640,360))
        else:
            cases[label]=([*cli,"3d","--output",folder,"run",project],folder,24,False,(640,360))

    summary_path=root/"results.json"
    if summary_path.is_file():
        summaries=json.loads(summary_path.read_text())
    for label in args.select or cases:
        command, movie, expected, expect_audio, dimensions=cases[label]
        result=monitor(command, root/label,gpu)
        if result["exit_code"] == 0:
            console=(root/label/"console.log").read_text(encoding="utf-8")
            if movie.is_dir():
                item = [json.loads(line) for line in console.splitlines() if line.startswith("{")][-1]
                movie=movie/item["movie"]
            output=video_info(probe,movie)
            result["video"]=output
            if output["dimensions"] != list(dimensions) or (expected is not None and output["frames"]!=expected) or output["audio"]!=expect_audio:
                result["verification_failed"]=True
            result["cli_output"]=console
        result["passed"] = result["exit_code"] == 0 and "verification_failed" not in result
        summaries[label]=result
        summary_path.write_text(json.dumps(summaries,indent=2)+"\n")
        print(label, result["total_seconds"], result.get("video"), "PASS" if result["passed"] else "FAILED",flush=True)
    if not all(summaries[label]["passed"] for label in (args.select or cases)):
        return 1
    return 0


if __name__=="__main__":
    raise SystemExit(main())
