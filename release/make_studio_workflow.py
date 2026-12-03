"""Edit a short proof from viewport recordings of the installed RC6 Studio."""

import argparse
import json
from pathlib import Path
import subprocess
from PIL import Image, ImageDraw, ImageFont, ImageOps

REPO=Path(__file__).resolve().parents[1]
OUT=REPO/"docs/assets/showcase"
WIDTH, HEIGHT, FPS=1000, 680, 14
CAPTIONS={
    "home":"Open the bundled Lantern current example",
    "example":"Explore its scenes in the storyboard",
    "import":"Paste the revised The Missing Beat JSON",
    "render":"Render the film locally",
    "play":"Play the saved film in Studio",
}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("ffmpeg","evidence","work","output"):
        parser.add_argument("--"+name,required=True,type=Path)
    args=parser.parse_args()
    args.work.mkdir(parents=True,exist_ok=True)
    args.output.mkdir(parents=True,exist_ok=True)
    timeline=json.loads((args.evidence/"capture-frames.json").read_bytes())
    selections={phase:[item for item in timeline if item["phase"]==phase] for phase in CAPTIONS}
    assert all(selections.values())
    font=ImageFont.truetype("segoeuib.ttf",23)
    small=ImageFont.truetype("segoeui.ttf",17)
    stages=[
        ("home",1.17,None,"studio-home.png"),
        ("example",1.30,None,"studio-example.png"),
        ("import",1.60,(0.9,2.48),None),
        ("render",1.55,(1.00,3.60),None),
        ("play",3.0,(.82,3.82),None),
    ]
    n=0
    for phase,duration,window,still in stages:
        group=selections[phase]
        for i in range(round(duration*FPS)):
            if still:
                original=Image.open(args.evidence/still)
            else:
                t=group[0]["time"]+window[0]+i/(round(duration*FPS)-1)*(window[1]-window[0])
                item=min(group,key=lambda shot:abs(shot["time"]-t))
                original=Image.open(args.evidence/item["file"])
            canvas=Image.new("RGB",(WIDTH,HEIGHT),"#141e1a")
            image=ImageOps.contain(original,(WIDTH,HEIGHT-53),Image.Resampling.LANCZOS)
            canvas.paste(image,((WIDTH-image.width)//2,0))
            draw=ImageDraw.Draw(canvas)
            draw.text((24,HEIGHT-40),CAPTIONS[phase],font=font,fill="#e8f8d2")
            draw.text((WIDTH-24,HEIGHT-37),"Recorded in RC6",font=small,fill="#a3c6ae",anchor="rt")
            canvas.save(args.work/f"{n:04}.jpg",quality=88)
            n+=1
    def ff(*cmd):
        subprocess.run([str(args.ffmpeg),"-nostdin","-hide_banner","-loglevel","error","-y",
                        *map(str,cmd)],check=True,timeout=100)
    video=OUT/"studio-workflow.mp4"
    ff("-framerate",FPS,"-i",args.work/"%04d.jpg","-an","-c:v","libx264","-crf","25",
       "-pix_fmt","yuv420p","-movflags","+faststart",video)
    ff("-v","error","-xerror","-i",video,"-f","null","-")
    shot=Image.open(args.evidence/"studio-playing.png").convert("RGB")
    shot.thumbnail((1240,820),Image.Resampling.LANCZOS)
    shot.save(OUT/"studio-preview.jpg",quality=91,optimize=True)
    for name in ("studio-preview.jpg","studio-workflow.mp4"):
        (args.output/name).write_bytes((OUT/name).read_bytes())


if __name__=="__main__":
    main()
