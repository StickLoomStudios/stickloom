
"""Build a private review sheet from representative decoded frames."""
import argparse
import io
import json
from pathlib import Path
import subprocess

from PIL import Image, ImageDraw, ImageFont


def frame(ffmpeg, film, seconds):
    result = subprocess.run([str(ffmpeg), "-v", "error", "-ss", str(seconds), "-i", str(film),
                             "-frames:v", "1", "-f", "image2pipe", "-vcodec", "png", "pipe:1"],
                            capture_output=True, check=True, timeout=20)
    return Image.open(io.BytesIO(result.stdout)).convert("RGB")


def review(root, ffmpeg):
    briefs = json.loads((root / "briefs.json").read_bytes())
    rows = []
    for brief in briefs:
        layout = "vertical" if brief["orientation"] == "Portrait" else "horizontal"
        directory = root / brief["slug"] / f"preview-{layout}"
        if (directory / "film.mp4").is_file() and (directory / "receipt.json").is_file():
            data = json.loads((directory / "receipt.json").read_bytes())
            rows.append((brief["slug"], directory / "film.mp4", data["frames"] / data["fps"]))
    width, height, gap = 310, 174, 13
    for start in range(0, len(rows), 4):
        batch = rows[start:start+4]
        sheet = Image.new("RGB", (gap + (width+gap)*3, gap + (height+42+gap)*len(batch)), "#121b15")
        draw = ImageDraw.Draw(sheet)
        style = ImageFont.truetype("segoeui.ttf", 17)
        for index, (slug, film, duration) in enumerate(batch):
            y = gap + index*(height+42+gap)
            draw.text((gap,y), slug.replace("-", " "), font=style, fill="#c8f099")
            for col, ratio in enumerate((.12, .48, .83)):
                asset = frame(ffmpeg,film,duration*ratio)
                asset.thumbnail((width,height), Image.Resampling.LANCZOS)
                x = gap + col*(width+gap)+(width-asset.width)//2
                sheet.paste(asset,(x,y+33+(height-asset.height)//2))
        sheet.save(root / f"creative-review-{1+start//4}.png")
    print("Decoded creative review frames for", len(rows), "2D films.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("ffmpeg", type=Path)
    args = parser.parse_args()
    review(args.root,args.ffmpeg)
