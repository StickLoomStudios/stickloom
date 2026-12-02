"""Check the same six decoded wide scenes across the illustrated competitor outputs."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from check_competitor_frames import CHECKS,check
from stickloom.media import executable


def frame_at(ffmpeg, movie, frame):
    when = max(0,(frame-.01)/30)
    decoded = subprocess.check_output([ffmpeg,"-v","error","-xerror","-threads","1","-ss",f"{when:.8f}",
        "-i",movie,"-an","-frames:v","1","-pix_fmt","rgb24","-threads","1","-f","rawvideo","-"],timeout=40)
    return np.frombuffer(decoded,np.uint8).reshape(720,1280,3)


def compare(folder, output, selected=None):
    ffmpeg = executable("ffmpeg")
    media = {"StickLoom":folder/"stickloom/film.mp4","Explainroo":folder/"explainroo.mp4",
             "Motion Canvas":folder/"motion-canvas.mp4","HyperFrames":folder/"hyperframes.mp4"}
    if selected is not None:
        media = {name: path for name, path in media.items() if name in selected}
    geometry = {key:check(movie) for key,movie in media.items()}
    rows = []
    for frame in CHECKS:
        reference = frame_at(ffmpeg,media["StickLoom"],frame).astype(np.int16)
        for key,movie in media.items():
            if key=="StickLoom":
                continue
            actual = frame_at(ffmpeg,movie,frame).astype(np.int16)
            delta = np.abs(actual-reference)
            rows.append({"frame":frame,"tool":key,"mean_abs_channel_delta":float(np.mean(delta)),
                         "fraction_pixels_within_24_per_channel":float(np.mean(np.max(delta,axis=2)<=24))})
    result = {"geometry":geometry,"samples":rows,
              "comparable":all(row["comparable"] for row in geometry.values()) and
                           all(row["fraction_pixels_within_24_per_channel"]>=.95 for row in rows)}
    output.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    assert result["comparable"], "Compared illustrations failed the measured equivalence gates."


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("round_directory",type=Path)
    cli.add_argument("receipt",type=Path)
    args=cli.parse_args()
    compare(args.round_directory,args.receipt)


if __name__ == "__main__":
    main()
