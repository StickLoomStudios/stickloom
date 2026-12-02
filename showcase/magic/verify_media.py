"""Decode a delivered picture and verify its exact stream contract."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from stickloom.media import executable, run, sha256


def verify(file, frames, size, audio=True):
    probe = executable("ffprobe")
    ffmpeg = executable("ffmpeg")
    info = json.loads(run([probe,"-v","error","-count_frames","-show_streams","-of","json",file],240))
    video = [stream for stream in info["streams"] if stream["codec_type"] == "video"]
    sound = [stream for stream in info["streams"] if stream["codec_type"] == "audio"]
    if len(video) != 1 or len(sound) != int(audio):
        raise ValueError(f"{file.name} has unexpected streams.")
    stream = video[0]
    if ((stream["width"],stream["height"]) != size or stream["avg_frame_rate"] != "30/1" or
            stream.get("pix_fmt") != "yuv420p" or int(stream["nb_read_frames"]) != frames or
            abs(float(stream["duration"])-frames/30) > .002):
        raise ValueError(f"{file.name} has unexpected size, rate, frame count or duration.")
    run([ffmpeg,"-nostdin","-v","error","-xerror","-i",file,"-f","null","-"],240)
    receipt = {"file":file.name,"sha256":sha256(file),"frames":frames,"size":list(size),"fps":30,
               "duration":float(stream["duration"]),"decode":"complete","codec":stream["codec_name"]}
    if audio:
        sample = sound[0]
        if (int(sample["sample_rate"]) != 48000 or sample["channels"] != 2 or
                abs(float(sample["duration"])-frames/30) > .025):
            raise ValueError(f"{file.name} has unexpected audio format or timing.")
        result = subprocess.run([ffmpeg,"-nostdin","-hide_banner","-i",file,"-vn","-af","ebur128=peak=true",
                                 "-f","null","-"],capture_output=True,check=True,timeout=180)
        metrics = result.stderr.decode(errors="replace").split("Summary:")[-1]
        lufs = float(re.search(r"I:\s*(-?[\d.]+) LUFS",metrics)[1])
        peak = float(re.search(r"Peak:\s*(-?[\d.]+) dBFS",metrics)[1])
        if not -35 <= lufs <= -8 or peak > -.4:
            raise ValueError(f"{file.name} failed the signal range check: {lufs} LUFS and {peak} dBTP.")
        receipt["audio"] = {"codec":sample["codec_name"],"channels":sample["channels"],"rate":48000,
                            "seconds":float(sample["duration"]),"integrated_lufs":lufs,"peak_dbtp":peak}
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file",type=Path)
    parser.add_argument("frames",type=int)
    parser.add_argument("width",type=int)
    parser.add_argument("height",type=int)
    parser.add_argument("--silent",action="store_true")
    args = parser.parse_args()
    print(json.dumps(verify(args.file,args.frames,(args.width,args.height),not args.silent),indent=2))


if __name__ == "__main__":
    main()
