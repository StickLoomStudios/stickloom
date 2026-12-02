"""Check delivered dimensions, frame counts, chapters, captions and audio signal."""
import argparse
import json
from pathlib import Path
import re
import subprocess

import numpy as np
from PIL import Image
from stickloom.media import executable, run, sha256


LENGTHS = {"the-last-ferry":42,"moon-phases":45,"planetary-gearbox":26,
           "transfer-loop":25,"meet-stickloom":54}
CUES = {"the-last-ferry":6,"moon-phases":6,"planetary-gearbox":3,
        "transfer-loop":3,"meet-stickloom":11}
MARK = re.compile(r"(\d{2}):(\d{2}):(\d{2})\.(\d{3})")


def ms(text):
    hours, minutes, seconds, milli = (int(x) for x in MARK.fullmatch(text).groups())
    return (((hours*60)+minutes)*60+seconds)*1000+milli


def inspect(folder, name, dimensions):
    ffmpeg, probe = executable("ffmpeg"), executable("ffprobe")
    video = folder/"film.mp4"
    seconds = LENGTHS[name]
    receipt = json.loads((folder/"receipt.json").read_bytes())
    if receipt["sha256"] != sha256(video) or receipt["draft"]:
        raise ValueError(f"{video}: the final render receipt does not match")
    info = json.loads(run([probe,"-v","error","-count_frames","-show_streams","-of","json",video],240))
    picture,audio = info["streams"]
    assert (picture["width"],picture["height"]) == dimensions
    assert picture["codec_name"] == "h264" and picture["avg_frame_rate"] == "30/1"
    assert int(picture["nb_read_frames"]) == 30*seconds
    assert abs(float(audio["duration"])-seconds) <= .04 and audio["codec_name"] == "aac"
    caption = (folder/"captions.vtt").read_text(encoding="utf-8")
    assert caption.startswith("WEBVTT")
    intervals = [tuple(ms(part.strip()) for part in row.split("-->")) for row in caption.splitlines() if "-->" in row]
    assert len(intervals) == CUES[name]
    assert all(0 <= begin < end <= seconds*1000+34 for begin,end in intervals)
    assert all(end <= next_begin+1 for (_,end),(next_begin,_) in zip(intervals,intervals[1:]))
    pcm = run([ffmpeg,"-nostdin","-v","error","-i",video,"-map","0:a:0","-ac","1","-ar","16000",
               "-f","s16le","pipe:1"],120)
    signal = np.frombuffer(pcm,dtype="<i2").astype(float) / 32768
    max_head, max_tail = 0., 0.
    for begin, end in intervals:
        segment = signal[begin*16:end*16]
        windows = segment[:len(segment)//320*320].reshape(-1,320)
        voiced = np.flatnonzero(np.sqrt(np.mean(windows*windows,axis=1)) >= .015)
        assert voiced.size >= 18, (name, begin, end, "no narration in caption interval")
        head = voiced[0] * .02
        tail = (len(windows)-1-voiced[-1]) * .02
        assert head <= 1.5 and tail > 0, (name, begin, end, "narration at caption boundary")
        max_head, max_tail = max(max_head,head), max(max_tail,tail)
    volume = subprocess.run(
        [ffmpeg,"-nostdin","-i",video,"-vn","-af","volumedetect","-f","null","-"],
        capture_output=True,text=True,errors="replace",check=True,timeout=120).stderr
    peak = float(re.search(r"max_volume: ([-.\d]+) dB",volume)[1])
    average = float(re.search(r"mean_volume: ([-.\d]+) dB",volume)[1])
    assert -15 < peak < -.1 and -39 < average < -8
    with Image.open(folder/"preview.webp") as preview:
        assert preview.n_frames > 1
    with Image.open(folder/"poster.webp") as poster:
        assert poster.size == dimensions
    return {"seconds":seconds,"frames":int(picture["nb_read_frames"]),"size":dimensions,
            "caption_cues":len(intervals),"peak_dbfs":peak,"mean_dbfs":average,"sha256":receipt["sha256"],
            "longest_caption_onset_seconds":round(max_head,2),"longest_caption_tail_seconds":round(max_tail,2)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("landscape",type=Path)
    parser.add_argument("portrait",type=Path)
    parser.add_argument("report",type=Path)
    args = parser.parse_args()
    result = {}
    for label,root,shape in (("landscape",args.landscape,(1280,720)),("portrait",args.portrait,(720,1280))):
        result[label] = {}
        for name in LENGTHS:
            result[label][name] = inspect(root/name,name,shape)
            print(name,label,result[label][name],flush=True)
    args.report.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")


if __name__ == "__main__":
    main()
