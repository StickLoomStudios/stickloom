"""Compare qualified librsvg output against the bounded native resvg frame pipeline."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from statistics import median
import subprocess
import sys
from time import perf_counter
import importlib.metadata

sys.path.insert(0, str(Path(__file__).resolve().parent))
from baseline import PROJECTS, Suite, digest, media_info, save

from stickloom import contracts, raster, twod, voice


MODES = {"qualified": None, "resvg-1": 1, "resvg-2": 2, "resvg-4": 4,
         "relay-2": 2, "relay-3": 3, "relay-4": 4}


def prepare(project, source, orientation):
    source.mkdir()
    story = contracts.load_story(project, orientation)
    schedule, _, _ = voice.schedule(story, source, None)
    composer = twod.full_canvas_composer if story.get("composition") == "full_canvas" else twod.diagram_composer
    count = 0
    time_start = perf_counter()
    for scene, length in zip(story["scenes"], schedule, strict=True):
        draw = composer(scene, orientation)
        for frame in range(length):
            (source / f"frame_{count:05}.svg").write_text(draw(frame / max(1, length - 1)), encoding="utf-8")
            count += 1
    return story, schedule, count, perf_counter() - time_start


def native_encode(producer_command, pixel_format, suite, output, size, frames):
    width, height = size
    start = perf_counter()
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    with (output.parent / "native.log").open("wb") as native_log, (output.parent / "encoder.log").open("wb") as encoder_log:
        producer = subprocess.Popen(producer_command,
                                    stdout=subprocess.PIPE, stdin=subprocess.DEVNULL, stderr=native_log, creationflags=flags)
        encoder = None
        try:
            command = [suite.ffmpeg, "-nostdin", "-n", "-v", "error", "-filter_threads", "1",
                       "-f", "rawvideo", "-pixel_format", pixel_format, "-video_size", f"{width}x{height}",
                       "-framerate", "30", "-i", "pipe:0"]
            command.extend(raster.x264_output(output, None, frames, 2))
            encoder = subprocess.Popen(command, stdin=producer.stdout, stdout=subprocess.DEVNULL,
                                       stderr=encoder_log, creationflags=flags)
            producer.stdout.close()
            code = encoder.wait(timeout=1200)
            if code != 0 or producer.wait(timeout=10) != 0:
                raise ValueError("The SVG renderer or encoder stopped. See native.log and encoder.log.")
        finally:
            for process in (encoder, producer):
                if process is not None and process.poll() is None:
                    process.kill()
                    process.wait(timeout=5)
    elapsed = perf_counter() - start
    lines = (output.parent / "native.log").read_text(encoding="utf-8").splitlines()
    return elapsed, json.loads(lines[-1])


def ordinary_encode(suite, staging, output, size, frames, lanes):
    if lanes == 1:
        elapsed = twod.encode(suite.ffmpeg, suite.ffprobe, staging, output, None, size, frames, 2)
        return elapsed, {"raster_workers": lanes}
    elapsed, links = raster.stream_encode(suite.ffmpeg, staging, output, None, size, frames, 30, 2)
    for lane in (staging / "lane-0", staging / "lane-1"):
        for frame in lane.glob("frame_*.svg"):
            frame.unlink()
        lane.rmdir()
    return elapsed + links, {"raster_workers": lanes, "lane_layout_seconds": links}


def require_ac(suite):
    battery = suite.psutil.sensors_battery()
    if battery is None or not battery.power_plugged:
        raise ValueError("Use the same AC power condition as the qualified primary suite.")


def run(args):
    if importlib.metadata.version("stickloom") != "0.1.0rc3":
        raise ValueError("Use the pinned qualified RC3 Python installation for this experiment.")
    media, output = args.performance_media.resolve(strict=True), args.output.resolve()
    suite = Suite(media, output)
    require_ac(suite)
    output.mkdir()
    reference = json.loads((media / "04-raw-metrics/python-primary-ac/results.json").read_bytes())
    raw = {}
    for key in args.cases:
        group = output / key
        group.mkdir()
        title, name, expected, size, _, _ = PROJECTS[key]
        original = next(row for row in reference if row["case"] == key)
        project = suite.projects / name
        staging = group / "svg"
        story, schedule, frames, compose_time = prepare(project, staging, "horizontal")
        if frames != expected:
            raise ValueError(f"Unexpected frame count from the frozen composer for {title}.")
        save(group / "input.json", {"project_sha256": digest(project), "prepared_svg_seconds": compose_time,
                                    "frames": frames, "dimensions": size, "title": title})
        runs = []
        for repeat in range(args.rounds):
            modes = args.modes[repeat % len(args.modes):] + args.modes[:repeat % len(args.modes)]
            for label in modes:
                require_ac(suite)
                proof = group / f"{repeat + 1:02}-{label}"
                proof.mkdir()
                movie = proof / "film.mp4"
                if label == "qualified":
                    seconds, stages = ordinary_encode(suite, staging, movie, size, frames, original["receipt"]["raster_workers"])
                else:
                    values = [*map(str, size), str(frames), str(MODES[label])]
                    if label.startswith("relay-"):
                        command = [args.frame_pipe, suite.ffmpeg, staging, proof / "lanes", *values]
                        pixel_format = "yuv420p"
                    else:
                        command = [args.native, staging, *values]
                        pixel_format = "rgba"
                    seconds, stages = native_encode(command, pixel_format, suite, movie, size, frames)
                require_ac(suite)
                voice.write_captions(proof, story, schedule)
                receipt = media_info(suite.ffmpeg, suite.ffprobe, movie, frames, size, False)
                same = receipt["decoded_hashes"] == original["media"][0]["decoded_hashes"]
                if (label == "qualified" or label.startswith("relay-")) and not same:
                    raise ValueError(f"The {label} pipeline output differs from the primary RC3 reference.")
                result = {"repeat": repeat + 1, "mode": label, "encode_pipeline_seconds": seconds,
                          "stages": stages, "exact_decoded_picture": same, "media": receipt}
                runs.append(result)
                save(proof / "result.json", result)
                print(f"{key} {repeat+1} {label} {seconds:.3f} s | exact picture {same}", flush=True)
        raw[key] = {label: {"median_s": median([r["encode_pipeline_seconds"] for r in runs if r["mode"] == label]),
                            "runs": [r for r in runs if r["mode"] == label]} for label in args.modes}
        save(output / "experiment.json", raw)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("performance_media", type=Path)
    cli.add_argument("native", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--cases", nargs="+", choices=("A", "B", "D", "K"), default=["A", "B"])
    cli.add_argument("--modes", nargs="+", choices=MODES, default=["qualified", "resvg-2", "resvg-4"])
    cli.add_argument("--frame-pipe", type=Path)
    cli.add_argument("--rounds", type=int, default=3)
    args = cli.parse_args()
    if args.rounds < 1 or len(set(args.modes)) != len(args.modes):
        cli.error("Select positive repetitions and unique modes.")
    if any(mode.startswith("relay-") for mode in args.modes):
        if args.frame_pipe is None:
            cli.error("Supply the native frame relay executable for relay modes.")
        args.frame_pipe = args.frame_pipe.resolve(strict=True)
    args.native = args.native.resolve(strict=True)
    run(args)


if __name__ == "__main__":
    main()
