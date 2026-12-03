"""Create the launch reel and lightweight previews from approved source exports."""

import argparse
from array import array
from math import exp, pi, sin
from pathlib import Path
import shutil
import subprocess
import wave

REPO = Path(__file__).resolve().parents[1]
CUTS = [("missing-beat",16.05,3.10), ("operation-toast",7.20,4.10),
        ("version-me",10.00,4.90), ("smallest-lighthouse",15.60,4.30)]
FPS = 30
TOTAL = 25


def score(path):
    """Render original synthesized plucks without external samples."""
    rate = 48000
    gain = (0.19,0.13,0.12,0.15)
    notes = (130.81,196,261.63,293.66,196,164.81,220,261.63,
             130.81,196,261.63,329.63,174.61,261.63,349.23,392)
    waveform = array("f",[0.0]) * (rate * TOTAL)
    for index in range(42):
        start = int(rate * (0.12 + index * 0.58))
        hz = notes[index % len(notes)]
        for offset in range(min(int(rate * .79),len(waveform)-start)):
            t=offset/rate
            attack=min(1,t*210)
            note=sin(2*pi*hz*t)+.19*sin(4*pi*hz*t)+.08*sin(6*pi*hz*t)
            waveform[start+offset] += gain[index%len(gain)]*attack*exp(-6.3*t)*note
    samples=array("h",(int(max(-1,min(1,sample))*32760) for sample in waveform))
    with wave.open(str(path),"wb") as stream:
        stream.setparams((1,2,rate,0,"NONE","not compressed"))
        stream.writeframes(samples.tobytes())


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("ffmpeg","media-root","example","cards","work","delivery"):
        parser.add_argument("--"+name,required=True,type=Path)
    args=parser.parse_args()
    args.work.mkdir(parents=True,exist_ok=True)
    args.delivery.mkdir(parents=True,exist_ok=True)
    showcase=REPO/"docs/assets/showcase"
    showcase.mkdir(parents=True,exist_ok=True)
    plan=[(args.media_root/slug/"original.mp4",start,duration) for slug,start,duration in CUTS]
    plan.extend([(args.cards/"source-card.jpg",None,2.0),(args.example,0,3.0),(args.cards/"end-card.jpg",None,3.60)])
    assert abs(sum(d for _,_,d in plan)-TOTAL)<.001

    def ff(*flags):
        subprocess.run([str(args.ffmpeg),"-hide_banner","-nostdin","-loglevel","error","-y",*map(str,flags)],
                       check=True,timeout=200)

    for number,(path,start,length) in enumerate(plan,1):
        source=["-loop","1","-framerate",FPS] if start is None else ["-ss",start]
        ff(*source,"-i",path,"-t",length,"-vf",
           "fps=30,scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2:color=0x20231f,setsar=1",
           "-an","-pix_fmt","yuv420p","-c:v","libx264","-preset","veryfast","-crf","16",args.work/f"clip-{number}.mp4")
    joined=args.work/"cut-order.txt"
    joined.write_text("".join(f"file clip-{i}.mp4\n" for i in range(1,len(plan)+1)),encoding="ascii")
    music=args.work/"workshop-score.wav"
    score(music)
    master=args.delivery/"stickloom-showreel-master.mp4"
    ff("-f","concat","-safe","1","-i",joined,"-i",music,"-map","0:v:0","-map","1:a:0",
       "-t",TOTAL,"-c:v","copy","-c:a","aac","-b:a","160k","-movflags","+faststart",master)
    web=showcase/"showreel-web.mp4"
    ff("-i",master,"-vf","scale=1280:720","-c:v","libx264","-crf","25","-preset","veryfast",
       "-c:a","aac","-b:a","80k","-movflags","+faststart",web)
    shutil.copyfile(web,args.delivery/web.name)
    ff("-ss","0","-i",master,"-t","8","-an","-vf","fps=11,scale=700:-2:flags=lanczos",
       "-c:v","libwebp_anim","-quality","68","-loop","0",showcase/"showreel-loop.webp")
    ff("-ss","1.12","-i",master,"-frames:v","1","-vf","scale=960:-2","-q:v","3",showcase/"showreel-poster.jpg")
    for slug,_,_ in CUTS:
        previous=args.media_root/slug/"original.mp4"
        ff("-i",previous,"-an","-vf","scale=854:-2:flags=lanczos","-c:v","libx264","-crf","27",
           "-preset","veryfast","-movflags","+faststart",showcase/(slug+".mp4"))
    ff("-i",args.example,"-an","-movflags","+faststart","-c:v","copy",showcase/"pull-a-thread.mp4")


if __name__ == "__main__":
    main()
