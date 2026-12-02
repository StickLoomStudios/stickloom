"""Render and verify the installed Windows candidate from a fresh directory."""
import argparse
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter
from zipfile import ZipFile

import stickloom
from stickloom.media import executable, sha256


def invoke(*args):
    result = subprocess.run([sys.executable, "-I", "-m", "stickloom.cli", *args],
                            check=True, text=True, encoding="utf-8", capture_output=True)
    return [json.loads(line) for line in result.stdout.splitlines() if line.startswith("{") and line.endswith("}")] or json.loads(result.stdout)


def verify_movie(movie, dimensions, frame_count, audio):
    probe = executable("ffprobe")
    ffmpeg = executable("ffmpeg")
    meta = json.loads(subprocess.check_output([probe, "-v", "error", "-show_streams", "-count_frames",
                                              "-of", "json", movie]))
    video = meta["streams"][0]
    assert (video["width"], video["height"], int(video["nb_read_frames"])) == (*dimensions, frame_count)
    assert [s["codec_name"] for s in meta["streams"]] == (["h264", "aac"] if audio else ["h264"])
    subprocess.run([ffmpeg, "-v", "error", "-xerror", "-i", movie, "-f", "null", "-"], check=True)
    return sha256(movie)


def verify_archive(path):
    with ZipFile(path) as archive:
        entries = json.loads(archive.read("checksums.json"))
        assert "production/production.json" in entries and "scene.blend" in entries
        assert set(archive.namelist()) == set(entries) | {"checksums.json"}
        for name, digest in entries.items():
            with archive.open(name) as member:
                assert hashlib.file_digest(member, "sha256").hexdigest() == digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--models", type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir()
    assert Path(stickloom.__file__).is_relative_to(Path(sys.prefix))
    start = perf_counter()
    report = {"version": version("stickloom"), "doctor": invoke("doctor"), "productions": {}}

    def example(name):
        path = output / f"{name}.json"
        subprocess.run([sys.executable, "-I", "-m", "stickloom.cli", "example", name, path], check=True)
        return path

    for name, orientation, resolution, dimensions in (
            ("full-canvas-reference", "horizontal", "360p", (640, 360)),
            ("native-reference", "vertical", "1080p", (1080, 1920))):
        project = example(name)
        assert invoke("validate", project, "--orientation", orientation)["valid"]
        run_options = ("--models", args.models) if args.models and orientation == "vertical" else ()
        out = output / name
        kwargs = ("--orientation", orientation, "--resolution", resolution, "--cache", output / "cache", *run_options)
        result = invoke("render", project, out, *kwargs)
        if "seconds_to_first_film" not in report:
            report["seconds_to_first_film"] = perf_counter() - start
        assert result["sha256"] == verify_movie(out / "film.mp4", dimensions, result["frames"], bool(run_options))
        assert (out / "captions.vtt").read_text().startswith("WEBVTT")
        hit = invoke("render", project, output / f"{name}-repeat", *kwargs)
        assert hit["cache_hit"] and result["sha256"] == hit["sha256"]
        report["productions"][name] = result

    projects = [example(name) for name in ("cam-and-follower", "cutaway-drive")]
    out = output / "3d"
    jobs = invoke("3d", "--output", out, "run", *projects)
    for job in jobs:
        assert job["state"] == "complete"
        job["verified_mp4_sha256"] = verify_movie(out / job["movie"], tuple(job["resolution"]), job["frames"], False)
        verify_archive(out / job["package"])
        report["productions"][job["id"]] = job
    repeat = invoke("3d", "--output", out, "run", *projects)
    assert all(job["encoded_reused"] and job["package_reused"] for job in repeat)
    first = jobs[0]
    frame = (out / first["scene"]).parent / "frames/frame-0012.png"
    assert frame.is_relative_to(output)
    frame.write_bytes(b"incomplete frame")
    recovered, = invoke("3d", "--output", out, "run", projects[0])
    assert (recovered["rendered_frames"], recovered["reused_frames"]) == (1, 23)
    assert verify_movie(out / recovered["movie"], tuple(recovered["resolution"]), recovered["frames"], False) == first["verified_mp4_sha256"]
    report["3d_recovery"] = recovered
    if args.models:
        narrated = output / "narrated-cam.json"
        voice = json.loads(projects[0].read_text())
        voice["id"] = "narrated-cam"
        voice["timeline"]["frames"] = 48
        voice["profiles"]["preview"]["narration"] = True
        voice["audio"] = {"voice": "puck", "cues": [{"start": 1, "end": 48, "text": "The cam turns."}]}
        narrated.write_text(json.dumps(voice), encoding="utf-8")
        job, = invoke("3d", "--output", out, "--models", args.models, "run", narrated)
        verify_movie(out / job["movie"], tuple(job["resolution"]), 48, True)
        captions = (out / job["movie"]).parent / "captions.vtt"
        assert "00:00:00.000 --> 00:00:02.000" in captions.read_text()
        report["productions"][job["id"]] = job
    (output / "verification.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("Four examples, verified cache hits, restored 3D frame and optional narration checks passed.", flush=True)


if __name__ == "__main__":
    main()
