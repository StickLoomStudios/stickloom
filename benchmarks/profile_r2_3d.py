"""Probe EEVEE initialization and lossless frame-writing choices."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from time import perf_counter

from PIL import Image

from stickloom.media import executable

SETTINGS = ((12,"separate"), (0,"separate"), (12,"persistent"), (0,"persistent"))


def hashes(folder):
    digest = hashlib.sha256()
    frames = sorted(folder.glob("*.png"))
    for frame in frames:
        with Image.open(frame) as image:
            digest.update(image.convert("RGB").tobytes())
    return len(frames), digest.hexdigest()


def line_seconds(line):
    matches = re.findall(r"(?:Time:|Saving:|Rendering:)\s*(\d+:\d+\.\d+)", line)
    return [sum(float(unit)*60**i for i,unit in enumerate(reversed(match.split(":")))) for match in matches]


def main():
    scene, output = map(Path, sys.argv[1:3])
    output.mkdir()
    blender = executable("blender")
    log = output/"profile.log"
    cases = [("compressed", 12), ("uncompressed", 0)]
    results = []
    for attempt in range(3):
        for label, level in (cases if attempt % 2 == 0 else list(reversed(cases))):
            folder = output/f"{label}-{attempt}"
            folder.mkdir()
            command = [blender, "-b", "--factory-startup", "--disable-autoexec", scene, "-t", "4",
                       "--python-expr", f"import bpy; bpy.context.scene.render.image_settings.compression={level}",
                       "-o", str(folder/"frame-####"), "-s", "1", "-e", "30", "-a"]
            start = perf_counter()
            process = subprocess.run(command, capture_output=True, timeout=180, check=True)
            elapsed = perf_counter() - start
            lines = process.stdout.decode(errors="replace")
            if not list(folder.glob("*.png")):
                raise ValueError(lines[-1000:])
            (folder/"blender.log").write_text(lines, encoding="utf-8")
            count, digest = hashes(folder)
            assert count == 30
            row = {"label":label, "attempt":attempt, "seconds":elapsed, "frames":count, "rgb_sha256":digest,
                   "png_bytes":sum(f.stat().st_size for f in folder.glob("*.png")),
                   "printed_times":[line_seconds(line) for line in lines.splitlines() if "Time:" in line]}
            print(row | {"printed_times":None}, flush=True)
            results.append(row)
            (output/"profile.json").write_text(json.dumps(results,indent=2)+"\n", encoding="utf-8")
    assert len({item["rgb_sha256"] for item in results}) == 1, "PNG choice changed decoded pixels."


if __name__ == "__main__":
    main()
