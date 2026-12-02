"""Exercise the delivered Windows cache without changing the system font inventory."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


def fixture():
    scenes = []
    for index in range(3):
        artwork = {}
        for orientation, (width, height) in (("horizontal", (1280, 720)), ("vertical", (720, 1280))):
            artwork[orientation] = {
                "svg": f'<svg viewBox="0 0 {width} {height}"><defs><linearGradient id="dye">'
                       '<stop stop-color="#1188aa"/><stop offset="1" stop-color="#ee9933"/>'
                       f'</linearGradient></defs><rect width="{width}" height="{height}" fill="#080b18"/>'
                       f'<circle id="subject" cx="160" cy="{height // 2 + 90 * index}" r="50" '
                       'fill="url(#dye)"/><text x="80" y="160" font-family="Segoe UI" '
                       'font-size="44" fill="#ffffff">Local cache</text></svg>',
                "animations": [{"target": "subject", "property": "translate_x", "keyframes": [
                    {"at": 0, "value": 0}, {"at": 1, "value": 240 + 80 * index}]}],
            }
        lines = ("See the blue light.", "It moves so fast.", "Now it can rest.")
        scenes.append({"renderer": "fframes", "title": f"Panel {index + 1}", "line": lines[index],
                       "explanation": "The colored dot crosses the dark field.", "duration_frames": 75 + index,
                       "artwork": artwork, "speaker": "Puck"})
    return {"format": "stickloom_mixed_v1", "composition": "full_canvas", "title": "Local cache qualification",
            "summary": "Three timed scene-local graphics exercise picture, speech and export reuse.",
            "fiction": True, "pacing": "natural", "scenes": scenes}


def run_matrix(args):
    root = args.output.resolve()
    root.mkdir()
    environment = {**os.environ, "STICKLOOM_FFMPEG": str(args.ffmpeg.resolve()),
                   "STICKLOOM_FFPROBE": str(args.ffprobe.resolve()),
                   "STICKLOOM_RASTER_NATIVE": str(args.native.resolve())}
    for option in ("FONTCONFIG_FILE", "FONTCONFIG_PATH"):
        environment.pop(option, None)
    base = fixture()
    completed = {}

    def render(label, source=base, *, orientation="horizontal", resolution="720p", models=False,
               fonts=None, cache="cache", raster="native"):
        sample = root / label
        sample.mkdir()
        project = sample / "project.json"
        project.write_text(json.dumps(source, indent=2) + "\n", encoding="utf-8")
        command = [sys.executable, "-I", "-B", "-m", "stickloom.cli", "render", str(project), str(sample / "export"),
                   "--cache", str(root / cache), "--raster", raster, "--orientation", orientation,
                   "--resolution", resolution]
        if models:
            command += ["--models", str(args.models.resolve())]
        env = environment if fonts is None else {**environment, "LOCALAPPDATA": str(fonts)}
        with (sample / "command.json").open("x", encoding="utf-8") as log:
            json.dump({"argv": command, "isolated_font_inventory": str(fonts) if fonts else None}, log, indent=2)
        result = subprocess.run(command, env=env, timeout=120, capture_output=True, text=True, encoding="utf-8")
        (sample / "render.log").write_text(result.stdout + "\n" + result.stderr, encoding="utf-8")
        result.check_returncode()
        export = sample / "export"
        receipt = json.loads((export / "receipt.json").read_text(encoding="utf-8"))
        with (sample / "decode.log").open("wb") as log:
            subprocess.run([str(args.ffmpeg.resolve()), "-nostdin", "-v", "error", "-xerror", "-i",
                            str(export / "film.mp4"), "-f", "null", "-"], check=True, timeout=60, stderr=log)
        if receipt["native_fallback"] or receipt["raster_backend"] != ("resvg" if raster == "native" else "librsvg"):
            raise RuntimeError(f"{label}: unexpected raster receipt")
        completed[label] = {**receipt, "full_decode": True}
        return receipt

    def expect(label, *, hit=False, reused=0, speech=0, frames=228, **kwargs):
        receipt = render(label, **kwargs)
        actual = tuple(receipt[key] for key in ("cache_hit", "reused_picture_frames", "reused_narration_scenes", "frames"))
        expected = (hit, reused, speech, frames)
        if actual != expected:
            raise RuntimeError(f"{label}: cache/frames {actual} versus {expected}")
        return receipt

    cold = expect("01-cold-native")
    if expect("02-unchanged", hit=True)["sha256"] != cold["sha256"]:
        raise RuntimeError("Unchanged cached MP4 differs")
    artwork = deepcopy(base)
    artwork["scenes"][1]["artwork"]["horizontal"]["svg"] = (
        artwork["scenes"][1]["artwork"]["horizontal"]["svg"].replace("#080b18", "#361126"))
    expect("03-middle-artwork", source=artwork, reused=152)
    captions = deepcopy(base)
    captions["scenes"][1]["line"] = "It shines so bright."
    if expect("04-caption-only", source=captions, reused=228)["sha256"] != cold["sha256"]:
        raise RuntimeError("Silent caption edit changed MP4 bytes")
    if captions["scenes"][1]["line"] not in (root / "04-caption-only/export/captions.vtt").read_text(encoding="utf-8"):
        raise RuntimeError("Edited caption is absent")
    narrated = expect("05-narration-initial", models=True, reused=228)
    if expect("06-narration-and-transcript", source=captions, models=True,
              reused=228, speech=2)["sha256"] == narrated["sha256"]:
        raise RuntimeError("Spoken transcript edit left the MP4 unchanged")
    retimed = deepcopy(base)
    retimed["scenes"][1]["duration_frames"] += 7
    expect("07-retimed", source=retimed, reused=152, frames=235)
    shared = deepcopy(base)
    for scene in shared["scenes"]:
        for orientation in ("horizontal", "vertical"):
            drawing = scene["artwork"][orientation]
            drawing["svg"] = drawing["svg"].replace("#1188aa", "#2288bd")
    expect("08-all-scene-shared-palette", source=shared)
    expect("09-portrait", orientation="vertical")
    expect("10-resolution", resolution="1080p")
    expect("11-compatibility-isolated", raster="compatibility")
    expect("12-back-to-native", hit=True)

    font_inventory = root / "isolated-localappdata"
    user_fonts = font_inventory / "Microsoft" / "Windows" / "Fonts"
    user_fonts.mkdir(parents=True)
    expect("13-new-font-inventory", fonts=font_inventory, cache="font-cache")
    shutil.copyfile(Path(os.environ["WINDIR"]) / "Fonts" / "segoeui.ttf", user_fonts / "inventory-test.ttf")
    expect("14-font-file-invalidation", fonts=font_inventory, cache="font-cache")

    verified_cache = root / "corruption-cache"
    expect("15-corruption-seed", cache=verified_cache.name)
    picture = next((verified_cache / "pictures").glob("*/picture.mkv"))
    receipt = json.loads(picture.with_name("receipt.json").read_text(encoding="utf-8"))
    with picture.open("r+b") as clip:
        clip.seek(140)
        original = clip.read(1)
        clip.seek(140)
        clip.write(bytes([original[0] ^ 1]))
    next((verified_cache / "exports").glob("*/receipt.json")).write_text("broken receipt", encoding="utf-8")
    if expect("16-corruption-rebuild", cache=verified_cache.name,
              reused=228 - receipt["frames"])["sha256"] != cold["sha256"]:
        raise RuntimeError("Recreated corrupt export differs")

    with ThreadPoolExecutor(max_workers=2) as pool:
        renders = [pool.submit(render, f"17-concurrent-{letter}", cache="concurrent-cache") for letter in "ab"]
        if any(rendered.result()["sha256"] != cold["sha256"] for rendered in renders):
            raise RuntimeError("Concurrent render differs")
    if expect("18-concurrent-cache-validated", cache="concurrent-cache", hit=True)["sha256"] != cold["sha256"]:
        raise RuntimeError("Concurrent cache differs")
    (root / "verification.json").write_text(json.dumps(completed, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"{len(completed)} exact delivered-runtime renders decoded and verified")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for parameter in ("output", "ffmpeg", "ffprobe", "native", "models"):
        parser.add_argument(parameter, type=Path)
    run_matrix(parser.parse_args())
