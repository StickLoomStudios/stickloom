"""Alternate installed versions on one equivalent cold 2D input."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import statistics
import subprocess
from time import perf_counter


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--before", required=True, type=Path, help="Python from the earlier installed release")
    parser.add_argument("--after", required=True, type=Path, help="Python from the newer installed release")
    parser.add_argument("--ffmpeg", required=True, type=Path)
    parser.add_argument("--ffprobe", required=True, type=Path)
    parser.add_argument("--rounds", type=int, default=3)
    args = parser.parse_args()
    if args.rounds < 3:
        parser.error("--rounds must be at least three")
    project, output, ffmpeg = (p.resolve(strict=True) for p in (args.project, args.output.parent, args.ffmpeg))
    output /= args.output.name
    output.mkdir()
    environment = {
        **os.environ,
        "STICKLOOM_FFMPEG": str(ffmpeg),
        "STICKLOOM_FFPROBE": str(args.ffprobe.resolve(strict=True)),
    }
    versions = {name: p.resolve(strict=True) for name, p in (("before", args.before), ("after", args.after))}
    report = {
        "project_sha256": hashlib.sha256(project.read_bytes()).hexdigest(),
        "ffmpeg": subprocess.check_output([ffmpeg, "-version"], text=True).splitlines()[0],
        "system": platform.platform(),
        "logical_cpus": os.cpu_count(),
        "runs": [],
    }
    report["builds"] = {
        name: subprocess.check_output(
            [exe, "-I", "-c", "import importlib.metadata as m, platform as p; print(m.version('stickloom'), p.python_version())"],
            text=True).strip() for name, exe in versions.items()
    }
    for repetition in range(args.rounds):
        order = tuple(versions) if repetition % 2 == 0 else tuple(reversed(versions))
        for name in order:
            dest = output / f"{repetition + 1:02d}-{name}"
            command = [versions[name], "-I", "-m", "stickloom.cli", "render", project, dest]
            start = perf_counter()
            process = subprocess.run(command, cwd=output, env=environment, check=True,
                                     capture_output=True, encoding="utf-8", timeout=300)
            elapsed = perf_counter() - start
            receipt = json.loads(process.stdout)
            decoded = subprocess.check_output(
                [ffmpeg, "-v", "error", "-xerror", "-threads", "1", "-i", dest / "film.mp4",
                 "-map", "0:v:0", "-pix_fmt", "yuv420p", "-f", "hash", "-"], text=True,
            ).strip()
            report["runs"].append({"round": repetition + 1, "candidate": name, "seconds": elapsed,
                                   "receipt": receipt, "decoded": decoded})
            (output / "results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
            print(name, repetition + 1, f"{elapsed:.2f} s", decoded, flush=True)
    hashes = {row["decoded"] for row in report["runs"]}
    formats = {(r["receipt"]["width"], r["receipt"]["height"], r["receipt"]["fps"], r["receipt"]["frames"])
               for r in report["runs"]}
    if len(hashes) != 1 or len(formats) != 1:
        raise ValueError("Decoded output or video format changed. Inspect results.json.")
    report["summary"] = {}
    for name in versions:
        samples = [row["seconds"] for row in report["runs"] if row["candidate"] == name]
        report["summary"][name] = {
            "median_seconds": statistics.median(samples), "min_seconds": min(samples),
            "max_seconds": max(samples), "sample_sd_seconds": statistics.stdev(samples),
        }
    (output / "results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report["summary"], indent=2), flush=True)


if __name__ == "__main__":
    main()
