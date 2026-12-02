"""Verify a recorded Studio launch and align it to its measured process start."""
import argparse
import json
from pathlib import Path
import subprocess

from baseline import digest, save
from screen_alignment import alignment


def inspect(directory, ffmpeg, ffprobe):
    receipt = json.loads((directory / "studio-startup.json").read_bytes())
    if (not 0 < receipt["listener_ms"] <= receipt["gallery_ms"] <= receipt["usable_project_ms"]
            or receipt["external_requests"] or receipt["checked_example"] != "Lantern current"):
        raise ValueError("The capture does not show a measured local Studio startup and selection.")
    movie = directory / "original.webm"
    metadata = json.loads(subprocess.check_output([ffprobe, "-v", "error", "-count_frames",
        "-show_entries", "stream=width,height,codec_name,nb_read_frames,avg_frame_rate", "-of", "json", movie],
        timeout=60))
    stream, = metadata["streams"]
    if (stream["width"], stream["height"], stream["avg_frame_rate"]) != (1920, 1080, "30/1"):
        raise ValueError("Unexpected original Studio capture format.")
    clock = json.loads((directory / "frame-clock.json").read_bytes())
    synchronized = alignment(clock, receipt["started_utc"], receipt["usable_project_ms"] / 1000,
                             int(stream["nb_read_frames"]))
    subprocess.run([ffmpeg, "-nostdin", "-v", "error", "-xerror", "-i", movie, "-f", "null", "-"],
                   check=True, timeout=60)
    return {**metadata, "alignment": synchronized, "full_decode": True, "sha256": digest(movie),
            "studio_startup": receipt, "frame_clock": clock}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for label in ("directory", "ffmpeg", "ffprobe"):
        cli.add_argument(label, type=Path)
    args = cli.parse_args()
    save(args.directory / "verification.json", inspect(args.directory, args.ffmpeg, args.ffprobe))


if __name__ == "__main__":
    main()
