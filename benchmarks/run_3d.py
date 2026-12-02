"""Benchmark the two Blender launch strategies and compare complete decoded video."""
import argparse
import hashlib
import json
from pathlib import Path
import statistics
import subprocess
import sys
from time import perf_counter

from stickloom.media import executable


def decoded_hash(ffmpeg, movie):
    process = subprocess.Popen(
        [ffmpeg, "-v", "error", "-xerror", "-threads", "1", "-i", movie, "-map", "0:v:0",
         "-c:v", "rawvideo", "-pix_fmt", "rgb24", "-threads", "1", "-f", "rawvideo", "-"],
        stdout=subprocess.PIPE,
    )
    try:
        digest = hashlib.file_digest(process.stdout, "sha256").hexdigest()
        if process.wait():
            raise ValueError(f"Failed to decode {movie}")
        return digest
    finally:
        process.stdout.close()


def render(target, options, fixtures, expected_reuse):
    start = perf_counter()
    cli = [sys.executable, "-m", "stickloom.cli", "3d", "--output", target, *options, "run", *fixtures]
    process = subprocess.run(cli, check=True, capture_output=True, text=True, encoding="utf-8")
    elapsed = perf_counter() - start
    results = [json.loads(line) for line in process.stdout.splitlines() if line.startswith("{")]
    assert len(results) == len(fixtures)
    for result in results:
        assert result["state"] == "complete" and result["encoded_reused"] == expected_reuse
    return elapsed, results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--examples", type=Path, default=Path("src/stickloom/examples"))
    args = parser.parse_args()
    args.output.mkdir()
    ffmpeg = executable("ffmpeg")
    names = ("cam-and-follower", "cutaway-drive")
    fixtures = [args.examples / (name + ".json") for name in names]
    results = {mode: [] for mode in ("separate", "fused", "repeat")}
    for repetition in range(args.runs):
        folders = {mode: args.output / f"{mode}-{repetition}" for mode in ("separate", "fused")}
        hashes = {}
        order = ("separate", "fused") if repetition % 2 == 0 else ("fused", "separate")
        for mode in order:
            elapsed, jobs = render(folders[mode], ["--separate-render"] if mode == "separate" else [],
                                   fixtures, expected_reuse=False)
            hashes[mode] = [decoded_hash(ffmpeg, folders[mode] / job["movie"]) for job in jobs]
            results[mode].append({"pipeline_elapsed": elapsed, "jobs": jobs, "decoded_hashes": hashes[mode]})
        elapsed, jobs = render(folders["fused"], [], fixtures, expected_reuse=True)
        results["repeat"].append({"pipeline_elapsed": elapsed, "jobs": jobs})
        assert hashes["fused"] == hashes["separate"], hashes
        print(repetition + 1, "decoded RGB hashes match on both examples", flush=True)
        (args.output / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    for mode, runs in results.items():
        print(mode, {name: statistics.median(run["jobs"][i]["wall_seconds"] for run in runs)
                     for i, name in enumerate(names)})


if __name__ == "__main__":
    main()
