"""Measure one edited picture in a ten-scene StickLoom production."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import re
import subprocess
import sys
from time import perf_counter

from stickloom import contracts, picture, twod
from stickloom.media import executable, run


def make_projects(source, output, speak=False):
    original = json.loads(source.read_bytes())
    original["title"] = "Estuary studies"
    scenes = original["scenes"]
    original["scenes"] = []
    for index in range(10):
        scene = deepcopy(scenes[index % len(scenes)])
        scene["title"] += f" {index + 1}"
        scene["duration_frames"] = 60
        if speak:
            scene["line"] = "A soft light."
        for variant in scene["artwork"].values():
            variant["svg"] = re.sub(r"(?<=stop-color=\")[0-9a-f#]+", f"#{0x162638 + index * 0x010501:06x}",
                                    variant["svg"], count=1, flags=re.I)
        original["scenes"].append(scene)
    edited = deepcopy(original)
    art = edited["scenes"][4]["artwork"]["horizontal"]
    art["svg"], replacements = re.subn(r"(?<=stop-color=\")[0-9a-f#]+", "#4e3a67", art["svg"], count=1, flags=re.I)
    assert replacements == 1
    paths = {}
    for name, project in (("original", original), ("edited", edited)):
        paths[name] = output / (name + ".json")
        paths[name].write_text(json.dumps(project, indent=2) + "\n", encoding="utf-8")
    return paths


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--source", type=Path, default=Path("src/stickloom/examples/lantern-current.json"))
    parser.add_argument("--models", type=Path)
    parser.add_argument("--check-corruption", action="store_true", help="Corrupt one local picture and recover it")
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir()
    paths = make_projects(args.source, output, bool(args.models))
    ffmpeg = executable("ffmpeg")
    report = {}
    cases = [("seed","original",True),("edited","edited",True),("fresh","edited",False),("repeat","edited",True)]
    if args.check_corruption:
        cases.append(("recovered","recovery",True))
    for name, project, use_cache in cases:
        if name == "recovered":
            story = json.loads(paths["edited"].read_bytes())
            story["summary"] += " Recovered after a local picture cache failure."
            paths["recovery"] = output/"recovery-input.json"
            paths["recovery"].write_text(json.dumps(story),encoding="utf-8")
            actual = contracts.load_story(paths["recovery"],"horizontal")
            fingerprint = picture.key(actual["scenes"][0],"full_canvas","horizontal",(1280,720),30,60,
                                      twod.renderer_signature(ffmpeg))
            entry = output/"cache/pictures"/fingerprint/"picture.mkv"
            if not entry.is_file():
                raise ValueError("The first picture entry was missing before the corruption test.")
            entry.write_bytes(b"damaged cache")
        destination = output / name
        options = ["--cache", output / "cache"] if use_cache else []
        if args.models:
            options += ["--models", args.models]
        started = perf_counter()
        result = subprocess.check_output([sys.executable, "-m", "stickloom.cli", "render", paths[project],
                                          destination, *options], text=True, encoding="utf-8", timeout=300)
        elapsed = perf_counter() - started
        receipt = json.loads(result)
        streams = []
        for kind, spec in (("video", "0:v:0"), ("audio", "0:a:0")) if args.models else (("video", "0:v:0"),):
            options = ["-pix_fmt", "yuv420p"] if kind == "video" else ["-c:a", "pcm_s16le"]
            streams.append(run([ffmpeg, "-v", "error", "-xerror", "-threads", "1", "-i", destination / "film.mp4",
                                "-map", spec, *options, "-f", "hash", "-"]).decode().strip())
        report[name] = {"seconds": elapsed, "hashes": streams, "receipt": receipt,
                        "captions": (destination / "captions.vtt").read_text(encoding="utf-8")}
        (output / "results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(name, f"{elapsed:.2f} s", receipt.get("reused_picture_scenes"), streams, flush=True)
    assert report["seed"]["hashes"][0] != report["edited"]["hashes"][0]
    assert report["edited"]["hashes"] == report["fresh"]["hashes"] == report["repeat"]["hashes"]
    assert report["edited"]["captions"] == report["fresh"]["captions"] == report["repeat"]["captions"]
    assert report["edited"]["receipt"]["reused_picture_scenes"] == 9
    assert report["edited"]["receipt"]["rendered_frames"] == 60
    assert report["repeat"]["receipt"]["cache_hit"]
    if args.check_corruption:
        assert report["recovered"]["hashes"] == report["fresh"]["hashes"]
        assert report["recovered"]["captions"] == report["fresh"]["captions"]
        assert report["recovered"]["receipt"]["reused_picture_scenes"] == 9


if __name__ == "__main__":
    main()
