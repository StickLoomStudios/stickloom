
"""Compare edited Studio releases on the same pinned native 2D renderer."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import statistics
import subprocess
from time import perf_counter


def digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def render(root, project, output):
    media = root / "media" / "bin"
    env = dict(os.environ, STICKLOOM_FFMPEG=str(media / "ffmpeg.exe"),
               STICKLOOM_FFPROBE=str(media / "ffprobe.exe"),
               STICKLOOM_RASTER_NATIVE=str(root / "native" / "stickloom-svg-probe.exe"))
    python = root / "python" / "python.exe"
    started = perf_counter()
    answer = subprocess.run([python, "-I", "-B", "-m", "stickloom.cli", "render", project, output,
                             "--orientation", "horizontal", "--resolution", "720p",
                             "--threads", "2", "--raster-workers", "2"],
                            env=env, capture_output=True, check=True, timeout=180)
    elapsed = perf_counter() - started
    movie = output / "film.mp4"
    receipt = json.loads(answer.stdout)
    probe = subprocess.run([media / "ffprobe.exe", "-v", "error", "-count_frames", "-show_streams",
                            "-of", "json", movie], env=env, capture_output=True, check=True, timeout=60)
    streams = json.loads(probe.stdout)["streams"]
    video = next(stream for stream in streams if stream["codec_type"] == "video")
    if int(video["nb_read_frames"]) != receipt["frames"] or video["width"] != 1280 or video["height"] != 720:
        raise ValueError("A delivered movie does not match its intended frame count and dimensions.")
    return {"seconds": round(elapsed, 3), "frames": receipt["frames"], "width": video["width"],
            "height": video["height"], "backend": receipt["raster_backend"], "sha256": digest(movie),
            "captions_sha256": digest(output / "captions.vtt")}


def compare(baseline, candidate, examples, output):
    output.mkdir()
    results = {}
    for name in ("lantern-current", "full-canvas-reference"):
        project = examples / (name + ".json")
        rows = {"rc4": [], "rc5": []}
        for trial in range(3):
            order = [("rc4", baseline), ("rc5", candidate)]
            if trial % 2:
                order.reverse()
            for release, runner in order:
                rows[release].append(render(runner, project, output / f"{name}-{release}-{trial+1}"))
        results[name] = {
            "runs": rows,
            "median_seconds": {release: statistics.median(row["seconds"] for row in trials)
                               for release, trials in rows.items()},
            "identical_mp4": len({row["sha256"] for trials in rows.values() for row in trials}) == 1,
            "identical_captions": len({row["captions_sha256"] for trials in rows.values() for row in trials}) == 1,
        }
    (output / "comparison.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    for name, result in results.items():
        print(name, result["median_seconds"], "identical MP4", result["identical_mp4"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for argument in ("baseline", "candidate", "examples", "output"):
        parser.add_argument(argument, type=Path)
    args = parser.parse_args()
    compare(args.baseline, args.candidate, args.examples, args.output)
