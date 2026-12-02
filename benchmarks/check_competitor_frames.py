"""Verify that a competitor timing refers to the intended animated carrier."""
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

from stickloom.media import executable, run

CHECKS = (0, 112, 224, 225, 337, 449)


def check(movie):
    ffmpeg, probe = (executable(name) for name in ("ffmpeg", "ffprobe"))
    raw=run([probe,"-v","error","-count_frames","-show_streams","-of","json",movie],120)
    streams=json.loads(raw)["streams"]
    video,=tuple(x for x in streams if x["codec_type"]=="video")
    result={"size":[video["width"],video["height"]],"frames":int(video["nb_read_frames"]),
            "fps":video["avg_frame_rate"],"codec":video["codec_name"],
            "duration":float(video["duration"]),
            "audio":any(x["codec_type"]=="audio" for x in streams),"positions":[]}
    if result["size"] != [1280,720]:
        return result | {"comparable":False}
    run([ffmpeg,"-nostdin","-v","error","-xerror","-i",movie,"-f","null","-"],120)
    result["full_decode"] = True
    result["silent"] = True
    if result["audio"]:
        pcm = run([ffmpeg, "-nostdin", "-v", "error", "-xerror", "-i", movie, "-map", "0:a:0",
                   "-c:a", "pcm_s16le", "-f", "s16le", "-"], 120)
        samples = np.frombuffer(pcm, dtype="<i2").astype(np.int32)
        result["audio_peak_pcm16"] = int(np.max(np.abs(samples), initial=0))
        result["silent"] = bool(len(samples) and result["audio_peak_pcm16"] <= 1)
    for frame in CHECKS:
        start,end=(210,640) if frame<225 else (640,1070)
        expected=start+(end-start)*(frame%225)/224
        # Input seek rewinds to a keyframe, then exact frame selection uses
        # decoded presentation time. Sub-nanosecond formatting is unnecessary.
        data=subprocess.check_output([ffmpeg,"-v","error","-xerror","-threads","1","-ss",f"{(frame-.01)/30 if frame>0 else 0:.7f}",
                                      "-i",movie,"-an","-frames:v","1","-pix_fmt","rgb24","-threads","1","-f","rawvideo","-"])
        if len(data)==0:
            result["positions"].append({"frame":frame,"error":"missing frame"})
            continue
        rgb=np.frombuffer(data,np.uint8).reshape((720,1280,3))
        y,x=np.where((rgb[...,0]>180)&(rgb[...,1]>135)&(rgb[...,2]<143))
        if x.size<2500:
            result["positions"].append({"frame":frame,"error":"carrier not detected"})
            continue
        actual=(int(x.min())+int(x.max())+1)/2
        extent=[int(x.max()-x.min()+1),int(y.max()-y.min()+1)]
        result["positions"].append({"frame":frame,"expected_x":expected,"actual_x":actual,"extent":extent,
                                    "matches":abs(actual-expected)<5 and abs(extent[0]-56)<5 and abs(extent[1]-66)<5})
    result["comparable"]=(result["frames"]==450 and result["fps"]=="30/1" and result["codec"]=="h264" and result["silent"] and
                          abs(result["duration"]-15)<.02 and all(p.get("matches") for p in result["positions"]))
    return result


def main():
    output=Path(sys.argv[1])
    videos=map(Path,sys.argv[2:])
    evidence = {}
    for movie in videos:
        if movie.is_file():
            evidence[str(movie)]=check(movie)
    output.write_text(json.dumps(evidence,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(evidence,indent=2))


if __name__=="__main__":
    main()
