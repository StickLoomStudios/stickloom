"""Repeat the same silent 450-frame rail render in four isolated installed tools."""
import argparse
import json
import os
from pathlib import Path
import shutil
from statistics import median, stdev
import subprocess
import sys
from time import perf_counter

from check_competitor_frames import check
from stickloom.media import executable

TOOLS = ("StickLoom", "HyperFrames", "Explainroo", "Motion Canvas")


def stages(tool, result, fixture):
    if tool == "StickLoom":
        return json.loads(result.stdout)["stages"]
    if tool == "Motion Canvas":
        row = json.loads((fixture / "motion-canvas/bench-result.json").read_bytes())
        return {"startup_seconds": row["startup_seconds"], "render_and_export_seconds": row["elapsed"]}
    lines = (result.stdout + b"\n" + result.stderr).decode(errors="replace").splitlines()
    if tool == "Explainroo":
        row = next(json.loads(line) for line in reversed(lines) if line.startswith('{"out":'))
        return {"browser_ready_seconds": row["timing"]["ready"], "render_frames_seconds": row["timing"]["frames"]}
    trace = [json.loads(line.split("[Render:trace] ", 1)[1]) for line in lines if "[Render:trace] {" in line]
    return {event["phase"] + "_seconds": event["durationMs"] / 1000 for event in trace
            if event.get("status") == "end" and "durationMs" in event}


def main():
    parse = argparse.ArgumentParser(description=__doc__)
    parse.add_argument("fixture", type=Path, help="Folder produced by competitor_fixture.py")
    parse.add_argument("output", type=Path)
    parse.add_argument("--rounds", type=int, default=3)
    parse.add_argument("--illustrated", action="store_true")
    parse.add_argument("--tools", nargs="+", choices=TOOLS, default=TOOLS)
    parse.add_argument("--hyperframes-browser", choices=("auto", "software"), default="software")
    parse.add_argument("--hyperframes-workers", type=int, choices=(1, 2), default=2)
    parse.add_argument("--timeout", type=int, default=180)
    parse.add_argument("--keep-going", action="store_true", help="continue other tools after a recorded failure")
    args = parse.parse_args()
    if args.rounds < 2:
        parse.error("Use at least two rounds.")
    selected = [index for index, tool in enumerate(TOOLS) if tool in args.tools]
    if args.illustrated and (0 not in selected or len(selected) < 2):
        parse.error("Illustrated comparison needs StickLoom and at least one other tool.")
    fixture, output = args.fixture.resolve(), args.output.resolve()
    output.mkdir()
    ffmpeg = executable("ffmpeg")
    ffprobe = executable("ffprobe")
    chrome = Path(os.environ["STICKLOOM_BROWSER"]).resolve(strict=True)
    env = {**os.environ, "EXPLAINROO_OFFLINE": "1", "DO_NOT_TRACK": "1",
           "EXPLAINROO_CHROME": str(chrome), "PRODUCER_HEADLESS_SHELL_PATH": str(chrome),
           "PRODUCER_BROWSER_GPU_MODE": args.hyperframes_browser,
           "EXPLAINROO_FFMPEG": str(ffmpeg), "EXPLAINROO_FFPROBE": str(ffprobe),
           "PATH": str(ffmpeg.parent) + os.pathsep + os.environ["PATH"]}
    movies = ["stickloom/film.mp4", "hyperframes.mp4", "explainroo.mp4", "motion-canvas.mp4"]
    results = []
    failures = {}
    for round_ in range(args.rounds):
        folder = output / f"round-{round_+1}"
        folder.mkdir()
        commands = [
            ([sys.executable,"-I","-m","stickloom.cli","render",fixture/"rail-project.json",folder/"stickloom"], folder),
            (["node",fixture/"hyperframes/node_modules/hyperframes/bin/hyperframes.mjs","render",
              fixture/"hyperframes/rail","--fps","30","--workers",str(args.hyperframes_workers),"--crf","18",
              "--output",folder/movies[1]],folder),
            (["node","run-rail.mjs",folder/movies[2]],fixture/"explainroo"),
            (["node",Path(__file__).resolve().with_name("run_motion_canvas.cjs"),fixture/"motion-canvas"],folder),
        ]
        motion_output = fixture/"motion-canvas/output/rail.mp4"
        for index in (selected if round_%2 == 0 else reversed(selected)):
            tool = TOOLS[index]
            if tool in failures:
                continue
            command, cwd = commands[index]
            if index == 3 and motion_output.exists():
                raise ValueError("Choose a fresh Motion Canvas output workspace without output/rail.mp4.")
            start = perf_counter()
            log = folder / (tool+".log")
            try:
                result = subprocess.run(command, cwd=cwd, env=env, capture_output=True, timeout=args.timeout)
            except subprocess.TimeoutExpired as error:
                log.write_bytes((error.stdout or b"") + b"\n" + (error.stderr or b"") + b"\nTimed out.\n")
                if not args.keep_going:
                    raise
                failures[tool] = {"round": round_ + 1, "timeout_s": args.timeout, "log": str(log)}
                continue
            elapsed = perf_counter() - start
            log.write_bytes(result.stdout + b"\n" + result.stderr)
            if result.returncode and args.keep_going:
                failures[tool] = {"round": round_ + 1, "exit_code": result.returncode, "log": str(log)}
                continue
            result.check_returncode()
            if index == 3:
                shutil.move(motion_output, folder/movies[index])
            geometry = check(folder/movies[index])
            measurements = stages(tool, result, fixture)
            results.append({"tool":tool,"round":round_+1,"seconds":elapsed,"verification":geometry,
                            "native_stages":measurements})
            (output/"runs.json").write_text(json.dumps(results,indent=2)+"\n",encoding="utf-8")
            if not geometry["comparable"]:
                if args.keep_going:
                    failures[tool] = {"round": round_ + 1, "comparable": False, "log": str(log)}
                    continue
                raise ValueError(f"Fixture comparability failed for {tool}. See runs.json.")
            print(tool,round_+1,round(elapsed,2),"s, checked",flush=True)
        if args.illustrated:
            from oxide.illustrated_parity import compare
            successful = [row["tool"] for row in results
                          if row["round"] == round_ + 1 and row["verification"]["comparable"]]
            if "StickLoom" in successful and len(successful) > 1:
                compare(folder, folder / "illustrated-parity.json", successful)
    summary = {}
    for tool in args.tools:
        if tool in failures:
            continue
        values = [r["seconds"] for r in results if r["tool"] == tool]
        points = [r["native_stages"] for r in results if r["tool"] == tool]
        media_stages = {key: median([row[key] for row in points]) for key in set.intersection(*[set(row) for row in points])}
        summary[tool] = {"median_seconds":median(values),"min_seconds":min(values),
                         "max_seconds":max(values),"sample_sd_seconds":stdev(values),"median_native_stages":media_stages}
    (output/"summary.json").write_text(json.dumps(summary,indent=2)+"\n",encoding="utf-8")
    if failures:
        (output/"failures.json").write_text(json.dumps(failures, indent=2)+"\n", encoding="utf-8")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
