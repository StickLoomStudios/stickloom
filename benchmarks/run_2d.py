"""Measure the installed 2D CLI with isolated cache and output directories."""
import argparse
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
from time import perf_counter

from stickloom.media import executable, sha256


def decoded_stream(ffmpeg, movie, stream, fmt):
    return subprocess.check_output([ffmpeg, "-v", "error", "-xerror", "-threads", "1", "-i", movie,
                                    "-map", stream, "-f", fmt, "-"])


def measure(root, name, repetition, threads, models=None):
    folder = root / f"{name}-{threads}-{repetition}"
    folder.mkdir()
    env = dict(os.environ)
    cli = [sys.executable, "-m", "stickloom.cli"]
    project = folder / "story.json"
    subprocess.run([*cli, "example", name, project], env=env, check=True)
    options = ["--threads", str(threads), "--cache", folder / "cache"]
    if models:
        options += ["--models", models]
    attempts = []
    cases = ("build", "repeat", "scene-edit", "fresh-edit") if models else ("build", "repeat", "scene-edit")
    for kind in cases:
        if kind == "scene-edit":
            data = json.loads(project.read_text(encoding="utf-8"))
            scene = data["scenes"][1]
            if "artwork" in scene:
                scene = scene["artwork"]["horizontal"]
            scene["animations"][0]["keyframes"][0]["value"] *= .9
            if scene["animations"][0]["keyframes"][0]["value"] == 0:
                scene["animations"][0]["keyframes"][1]["value"] *= .9
            project.write_text(json.dumps(data), encoding="utf-8")
        start = perf_counter()
        output = folder / kind
        selected = (["--threads", str(threads), "--models", models] if kind == "fresh-edit" else options)
        result = subprocess.run([*cli, "render", project, output, *selected], env=env, check=True,
                                capture_output=True, text=True, encoding="utf-8")
        elapsed = perf_counter() - start
        payload = json.loads(result.stdout)
        payload.update(case=kind, elapsed_seconds=elapsed, project_sha256=sha256(project))
        attempts.append(payload)
    assert attempts[0]["sha256"] == attempts[1]["sha256"]
    assert attempts[0]["sha256"] != attempts[2]["sha256"]
    assert attempts[1]["cache_hit"] and not attempts[2]["cache_hit"]
    if models:
        assert attempts[2]["reused_narration_scenes"] == len(attempts[2]["scene_frames"])
        assert attempts[3]["reused_narration_scenes"] == 0
        import numpy as np

        ffmpeg = executable("ffmpeg")
        cold, cached, fresh = (folder / case / "film.mp4" for case in ("build", "scene-edit", "fresh-edit"))
        audio = [decoded_stream(ffmpeg, movie, "0:a:0", "s16le") for movie in (cold, cached, fresh)]
        assert audio[0] == audio[1], "the art edit altered reused speech"
        assert attempts[2]["scene_frames"] == attempts[3]["scene_frames"]
        assert decoded_stream(ffmpeg, cached, "0:v:0", "hash") == decoded_stream(ffmpeg, fresh, "0:v:0", "hash")
        cached_pcm, fresh_pcm = (np.frombuffer(data, dtype="<i2").astype(float) for data in audio[1:])
        similarity = float(np.corrcoef(cached_pcm, fresh_pcm)[0, 1])
        assert similarity >= .97, similarity
        attempts[2].update(cached_audio_bit_exact=True, fresh_video_bit_exact=True, fresh_audio_correlation=similarity)
    (folder / "run.json").write_text(json.dumps(attempts, indent=2), encoding="utf-8")
    return attempts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--threads", type=int, nargs="+", default=[2])
    parser.add_argument("--models", type=Path)
    args = parser.parse_args()
    args.output.mkdir()
    ffmpeg = executable("ffmpeg")
    data = {
        "ffmpeg": subprocess.check_output([ffmpeg, "-version"], text=True).splitlines()[0],
        "python": sys.version,
        "cases": [],
    }
    for name in ("native-reference", "full-canvas-reference"):
        for threads in args.threads:
            runs = [measure(args.output, name, i, threads, args.models) for i in range(args.runs)]
            medians = {case: statistics.median([r[i]["elapsed_seconds"] for r in runs])
                       for i, case in enumerate(run["case"] for run in runs[0])}
            data["cases"].append({"example": name, "threads": threads, "median_seconds": medians, "runs": runs})
            print(name, threads, medians, flush=True)
    (args.output / "results.json").write_text(json.dumps(data, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
