"""Check delivered timing, picture, speech and captions on a matched pair of exports."""
import argparse
from fractions import Fraction
import json
from math import isfinite
from pathlib import Path
from statistics import median
import subprocess

from baseline import media_info, save


PICTURE_FIELDS = ("codec_name", "profile", "pix_fmt", "sample_aspect_ratio", "color_range",
                  "color_space", "color_transfer", "color_primaries", "field_order", "start_time")
SPEECH_FIELDS = ("codec_name", "profile", "sample_rate", "channels", "channel_layout", "start_time")


def formats(ffprobe, movie):
    command = [ffprobe, "-v", "error", "-show_streams", "-of", "json", movie]
    result = {}
    for stream in json.loads(subprocess.check_output(command, timeout=30))["streams"]:
        kind = stream["codec_type"]
        if kind in result:
            raise ValueError(f"{movie} contains multiple {kind} streams.")
        if kind in ("video", "audio"):
            fields = PICTURE_FIELDS if kind == "video" else SPEECH_FIELDS
            result[kind] = {name: stream.get(name) for name in fields}
    return result


def stream_digests(row):
    lines = [line for line in row["decoded_hashes"] if not line.startswith("#")]
    return [line.rsplit(",", 1)[-1].strip() for line in lines]


def picture_clock(ffprobe, movie, expected_frames):
    command = [ffprobe, "-v", "error", "-threads", "1", "-select_streams", "v:0", "-show_frames",
               "-show_streams", "-show_entries", "frame=best_effort_timestamp:stream=time_base",
               "-of", "json", movie]
    probe = json.loads(subprocess.check_output(command, timeout=480))
    ticks = [int(frame["best_effort_timestamp"]) for frame in probe["frames"]]
    base = Fraction(probe["streams"][0]["time_base"])
    if len(ticks) != expected_frames or any(a >= b for a, b in zip(ticks, ticks[1:])):
        raise ValueError(f"{movie} does not contain the expected ordered presentation timestamps.")
    errors = [abs(tick * base - Fraction(index, 30)) for index, tick in enumerate(ticks)]
    if max(errors) > base / 2:
        raise ValueError(f"{movie} departs from the expected 30 fps presentation clock.")
    return {"time_base": str(base), "first_timestamp_ticks": ticks[0], "last_timestamp_ticks": ticks[-1],
            "largest_frame_rounding_error_s": float(max(errors))}


def field(line, key):
    token = next(item for item in line.split() if item.startswith(key + ":"))
    return float(token.split(":", 1)[1])


def table(path, key, expected_frames, first_frame):
    rows = [line for line in path.read_text(encoding="utf-8").splitlines() if line.startswith("n:")]
    if len(rows) != expected_frames:
        raise ValueError(f"{path.name} does not cover all frames.")
    values = []
    for index, line in enumerate(rows, first_frame):
        if field(line, "n") != index:
            raise ValueError(f"{path.name} contains a frame sequence gap.")
        values.append(field(line, key))
    finite = [value for value in values if isfinite(value)]
    finite_indices = [index for index, value in enumerate(values) if isfinite(value)]
    result = {"tested_frames": len(values), "finite_median": median(finite) if finite else None,
              "lowest_finite": min(finite) if finite else None,
              "lowest_finite_indices_zero_based": sorted(finite_indices, key=values.__getitem__)[:8]}
    if key == "psnr_avg":
        result["frames_with_infinite_psnr"] = len(values) - len(finite)
    else:
        result["frames_with_reported_ssim_one"] = values.count(1.0)
    return result


def visual_metrics(ffmpeg, output, before, after, frames):
    filters = ("[0:v]settb=AVTB,setpts=PTS-STARTPTS,split=2[bp][bs];"
               "[1:v]settb=AVTB,setpts=PTS-STARTPTS,split=2[ap][ats];"
               "[bp][ap]psnr=stats_file=psnr.log:stats_version=2[op];"
               "[bs][ats]ssim=stats_file=ssim.log[os]")
    subprocess.run([ffmpeg, "-nostdin", "-v", "error", "-xerror", "-threads", "1", "-i", before,
        "-threads", "1", "-i", after, "-filter_complex_threads", "2", "-filter_complex", filters,
        "-map", "[op]", "-map", "[os]", "-f", "null", "-"], cwd=output, check=True, timeout=1800)
    return {"psnr_db": table(output / "psnr.log", "psnr_avg", frames, 1),
            "ssim": table(output / "ssim.log", "All", frames, 1)}


def contact_sheet(ffmpeg, output, before, after, indices):
    select = "+".join(f"eq(n,{i})" for i in indices)
    layout = (f"select='{select}',scale=480:270:force_original_aspect_ratio=decrease,"
              "pad=480:270:(ow-iw)/2:(oh-ih)/2:0x111a2a,setsar=1")
    filters = (f"[0:v]{layout}[b];[1:v]{layout}[a];[b][a]hstack=inputs=2,"
               f"tile=1x{len(indices)}:nb_frames={len(indices)}:padding=8:color=0x111a2a[out]")
    subprocess.run([ffmpeg, "-nostdin", "-v", "error", "-xerror", "-n", "-threads", "1", "-i", before,
        "-threads", "1", "-i", after, "-filter_complex_threads", "2", "-filter_complex", filters,
        "-map", "[out]", "-frames:v", "1", "-update", "1", output / "contact-sheet.png"],
        check=True, timeout=600)
    if not (output / "contact-sheet.png").is_file():
        raise ValueError("The comparison did not produce a contact sheet.")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for key in ("before", "after", "output"):
        cli.add_argument(key, type=Path)
    for key in ("ffmpeg", "ffprobe"):
        cli.add_argument(f"--{key}", type=Path, required=True)
    for key in ("frames", "width", "height"):
        cli.add_argument(f"--{key}", type=int, required=True)
    cli.add_argument("--narrated", action="store_true")
    cli.add_argument("--review-frames", nargs="+", type=int, required=True)
    args = cli.parse_args()
    indices = sorted(set(args.review_frames))
    if len(indices) > 14 or indices[0] < 0 or indices[-1] >= args.frames:
        cli.error("Review up to 14 valid, zero-based frames per contact sheet.")
    if min(args.width, args.height) < 2:
        cli.error("Supply the matching movie dimensions.")
    before, after = (path.resolve(strict=True) for path in (args.before, args.after))
    ffmpeg, ffprobe = (path.resolve(strict=True) for path in (args.ffmpeg, args.ffprobe))
    output = args.output.resolve()
    output.mkdir()
    rows = [media_info(ffmpeg, ffprobe, path, args.frames, (args.width, args.height), args.narrated)
            for path in (before, after)]
    a, b = map(stream_digests, rows)
    identical_picture = a[0] == b[0]
    before_formats, after_formats = (formats(ffprobe, path) for path in (before, after))
    report = {"before": rows[0], "after": rows[1], "exact_decoded_picture": identical_picture,
              "exact_decoded_speech": a[1:] == b[1:] if args.narrated else None,
              "exact_caption_bytes": rows[0]["captions_sha256"] == rows[1]["captions_sha256"],
              "container_stream_settings_match": before_formats == after_formats,
              "before_stream_settings": before_formats, "after_stream_settings": after_formats,
              "before_picture_clock": picture_clock(ffprobe, before, args.frames),
              "after_picture_clock": picture_clock(ffprobe, after, args.frames),
              "review_frames_zero_based": indices, "contact_sheet_columns": ["before", "after"]}
    if not identical_picture:
        report["pixel_metrics"] = visual_metrics(ffmpeg, output, before, after, args.frames)
    contact_sheet(ffmpeg, output, before, after, indices)
    save(output / "quality.json", report)


if __name__ == "__main__":
    main()
