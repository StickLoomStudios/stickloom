"""Edit the R2 reels from actual RC6 films and a recorded before-and-after."""

import argparse
from pathlib import Path
import subprocess
from PIL import Image, ImageDraw, ImageFont

from make_launch_reel import score

REPO = Path(__file__).resolve().parents[1]
MEDIA = REPO / "docs/assets/showcase"
INK = "#191d1a"
LIME = "#d5ef68"
PAPER = "#f6ecd7"

PLANS = {
    "v2": (
        ("missing-beat",15.75,3.7), ("operation-toast",9.70,3.2), ("version-me",11.2,3.3),
        ("please-do-not-fold",23.05,3.1), ("smallest-lighthouse",16.1,2.7), ("gearbox",.83,1.6), ("revision",15.38,5.3), ("end",0,1.3),
    ),
    "short": (
        ("missing-beat",16.15,2.6), ("operation-toast",9.78,2.55), ("version-me",11.8,2.25),
        ("please-do-not-fold",24.05,2.15), ("smallest-lighthouse",17.2,2.25), ("gearbox",1.0,1.25), ("revision",15.45,4.65), ("end",0,1.2),
    ),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("ffmpeg","media","evidence","work","delivery","mark"):
        parser.add_argument("--"+name,required=True,type=Path)
    args=parser.parse_args()
    args.work.mkdir(parents=True,exist_ok=True)
    args.delivery.mkdir(parents=True,exist_ok=True)
    args.work=args.work.resolve()
    args.delivery=args.delivery.resolve()

    def ff(*cmd):
        subprocess.run([str(args.ffmpeg),"-nostdin","-hide_banner","-loglevel","error","-y",
                        *map(str,cmd)],check=True,timeout=180)

    def font(size):
        return ImageFont.truetype("segoeuib.ttf",size)

    def title_image(w,h,kind):
        target=args.work/f"{kind}-{w}.png"
        image=Image.new("RGBA",(w,h),color=(0,0,0,0))
        draw=ImageDraw.Draw(image)
        if kind=="end":
            draw.rectangle((0,0,w,h), fill=INK)
            logo=Image.open(args.mark).convert("RGBA")
            icon=round(w*.10)
            logo.thumbnail((icon,icon),Image.Resampling.LANCZOS)
            y=round(h*.29)
            image.alpha_composite(logo,((w-logo.width)//2,y))
            draw.text((w/2,y+icon+34),"StickLoom",fill=PAPER,font=font(round(w*.072)),anchor="mt")
            draw.text((w/2,y+icon+round(w*.14)),"Make animation. Own every frame.",
                      fill=LIME,font=font(round(w*.033)),anchor="mt")
        elif w>h:
            draw.rectangle((0,0,w,95),fill=INK)
            draw.rectangle((0,h-140,w,h),fill=INK)
            draw.text((48,25),"The Missing Beat",fill=PAPER,font=font(48))
            draw.text((w-48,38),"One added vertical motion track",fill=LIME,font=font(31),anchor="ra")
            draw.text((48,h-100),"Original",fill=PAPER,font=font(42))
            draw.text((w/2+48,h-100),"With the bounce",fill=LIME,font=font(42))
        else:
            draw.text((w/2,42),"The Missing Beat",fill=PAPER,font=font(52),anchor="mt")
            draw.text((50,147),"Original",fill=PAPER,font=font(37))
            draw.text((50,950),"With the bounce",fill=LIME,font=font(37))
            draw.text((w/2,1808),"One added vertical motion track",fill=LIME,font=font(36),anchor="mt")
        image.save(target)
        return target

    gear=args.work/"gearbox"
    gear.mkdir(exist_ok=True)
    source=Image.open(REPO/"docs/media/planetary-gearbox.webp")
    for i in range(source.n_frames):
        source.seek(i)
        source.convert("RGB").save(gear/f"{i:04}.png")
    gearbox=args.work/"gearbox.mp4"
    ff("-framerate","12","-i",gear/"%04d.png","-an","-c:v","libx264","-pix_fmt","yuv420p",gearbox)
    music=args.work/"score.wav"
    score(music)
    encoder=("-an","-pix_fmt","yuv420p","-c:v","libx264","-preset","veryfast","-crf","17","-threads","3")

    for style, vertical in (("v2", False), ("short",False), ("vertical",True)):
        w,h=(1080,1920) if vertical else (1920,1080)
        plan=PLANS["short" if vertical else style]
        timeline=args.work/f"timeline-{style}.txt"
        segments=[]
        for i,(slug,start,length) in enumerate(plan):
            output=args.work/f"{style}-{i:02}.mp4"
            if slug=="end":
                ff("-loop","1","-framerate","30","-i",title_image(w,h,slug),"-t",length,*encoder,output)
            elif slug=="revision":
                fields=["-ss",start,"-i",args.evidence/"missing-beat-before.mp4",
                        "-ss",start,"-i",args.evidence/"missing-beat-after.mp4","-i",title_image(w,h,slug)]
                if vertical:
                    vf=("[0:v]fps=30,crop=800:570:12:70,scale=1000:712,pad=1080:1920:40:200:0x191d1a[a];"
                        "[1:v]fps=30,crop=800:570:12:70,scale=1000:712[b];[a][b]overlay=40:1003[base];"
                        "[base][2:v]overlay=0:0,setsar=1")
                else:
                    vf=("[0:v]fps=30,crop=816:714:16:0,scale=960:840,pad=1920:1080:0:97:0x191d1a[a];"
                        "[1:v]fps=30,crop=816:714:16:0,scale=960:840[b];[a][b]overlay=960:97[base];"
                        "[base][2:v]overlay=0:0,setsar=1")
                ff(*fields,"-filter_complex_threads","2","-filter_complex",vf,"-t",length,*encoder,output)
            else:
                if slug=="gearbox":
                    input_=gearbox
                    fit="scale=1080:-2,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:0x182928" if vertical else "scale=1440:-2,pad=1920:1080:(ow-iw)/2:(oh-ih)/2:0x182928"
                elif vertical and slug=="missing-beat":
                    input_=args.media/"missing-beat-portrait/original.mp4"
                    fit="scale=1080:1920"
                else:
                    input_=args.media/slug/"original.mp4"
                    if vertical and slug in ("smallest-lighthouse","please-do-not-fold"):
                        fit="scale=1080:-2,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:0x172732"
                    elif vertical:
                        offset={"operation-toast":870,"version-me":650}[slug]
                        fit=f"crop=606:1080:{offset}:0,scale=1080:1920"
                    else:
                        fit="scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2:0x191d1a"
                ff("-ss",start,"-i",input_,"-t",length,"-vf",fit+",fps=30,setsar=1",*encoder,output)
            segments.append(output)
        timeline.write_text("".join(f"file {p.name}\n" for p in segments),encoding="ascii")
        duration=sum(item[2] for item in plan)
        out=args.delivery/f"stickloom-showreel-{style}.mp4"
        ff("-f","concat","-safe","1","-i",timeline,"-i",music,"-t",f"{duration:.3f}",
           "-map","0:v","-map","1:a","-c:v","copy","-c:a","aac","-b:a","144k",
           "-af",f"afade=t=out:st={duration-.48:.2f}:d=0.48","-movflags","+faststart",out)
        ff("-v","error","-xerror","-i",out,"-f","null","-")

    master=args.delivery/"stickloom-showreel-v2.mp4"
    ff("-i",master,"-vf","scale=1280:720","-c:v","libx264","-crf","27","-preset","veryfast","-threads","3",
       "-c:a","aac","-b:a","88k","-movflags","+faststart",MEDIA/"showreel-web.mp4")
    ff("-i",master,"-t","6.4","-an","-vf","fps=10,scale=640:-2:flags=lanczos","-c:v","libwebp_anim",
       "-quality","66","-loop","0",MEDIA/"showreel-loop.webp")
    ff("-ss","1.3","-i",master,"-frames:v","1","-vf","scale=960:-2","-q:v","3",MEDIA/"showreel-poster.jpg")


if __name__=="__main__":
    main()
