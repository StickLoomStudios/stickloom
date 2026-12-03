"""Create review concepts and GitHub artwork from authorized StickLoom frames."""

from base64 import b64encode
from pathlib import Path
import argparse
import json
from statistics import median
import subprocess

from make_launch_art import branded_mark, graphic, picture, rect, text

PAPER = "#f6ecd7"
INK = "#191d1a"
LIME = "#d5ef68"
TEAL = "#8ccfc1"
REPO = Path(__file__).resolve().parents[1]


def still(ffmpeg, source, directory, name, time, crop=None, width=1180):
    filename = directory / (name + ".jpg")
    filters = (crop + "," if crop else "") + f"scale={width}:-2:flags=lanczos"
    subprocess.run([str(ffmpeg), "-hide_banner", "-nostdin", "-loglevel", "error", "-y",
                    "-ss", str(time), "-i", str(source), "-frames:v", "1", "-vf", filters,
                    "-q:v", "3", str(filename)], check=True, timeout=45)
    return b64encode(filename.read_bytes()).decode("ascii")


def brand(x, y, size, fg):
    return branded_mark(x, y, size) + text(x + size + 16, y + size * .74, "StickLoom", size * .68, fg, 760)


def cinema(stage, light=False, mobile=False):
    if mobile:
        return graphic(720, 680, "StickLoom cinematic mobile hero",
            rect(0, 0, 720, 680, INK) + picture(0, 0, 720, 452, stage)
            + '<defs><linearGradient id="shade" x2="0%" y2="100%"><stop stop-color="#191d1a" stop-opacity="0"/><stop offset="1" stop-color="#191d1a"/></linearGradient></defs>'
            + rect(0, 335, 720, 122, "url(#shade)")
            + brand(37, 423, 46, PAPER) + text(36, 545, "Make animation.", 62, PAPER, 770, spacing=-2)
            + text(36, 620, "Own every frame.", 61, LIME, 770, spacing=-2))
    base = PAPER if light else INK
    fg = INK if light else PAPER
    accent = "#455a28" if light else LIME
    gradient = f'<defs><linearGradient id="sweep"><stop stop-color="{base}"/><stop offset=".53" stop-color="{base}"/><stop offset=".75" stop-color="{base}" stop-opacity=".38"/><stop offset="1" stop-color="{base}" stop-opacity="0"/></linearGradient></defs>'
    body = gradient + rect(0, 0, 1600, 584, base) + picture(565, 0, 1035, 584, stage)
    body += rect(0, 0, 1080, 584, "url(#sweep)") + brand(70, 63, 63, fg)
    body += text(66, 297, "Make animation.", 80, fg, 770, spacing=-3)
    body += text(66, 397, "Own every frame.", 80, accent, 770, spacing=-3)
    return graphic(1600, 584, "The Missing Beat takes the stage in StickLoom", body)


def editorial(cup, toast, rain):
    body = rect(0, 0, 1600, 584, PAPER)
    body += '<path d="M0 415Q210 345 438 584H0Z" fill="#efab80"/><circle cx="1360" cy="474" r="189" fill="#d5ef68"/>'
    body += brand(77, 59, 55, INK)
    body += text(76, 258, "Make animation.", 78, INK, 780, spacing=-3)
    body += text(74, 350, "Own every frame.", 76, INK, 780, spacing=-3)
    body += '<g transform="rotate(-6 945 290)">' + rect(743, 51, 421, 447, "#fff6e5", 22) + picture(762, 70, 382, 409, cup) + '</g>'
    body += '<g transform="rotate(8 1367 258)">' + rect(1154, 54, 382, 245, "#fff6e5", 19) + picture(1170, 70, 350, 211, toast) + '</g>'
    body += '<g transform="rotate(-5 1357 438)">' + rect(1199, 337, 337, 195, "#fff6e5", 17) + picture(1211, 349, 313, 171, rain) + '</g>'
    return graphic(1600, 584, "StickLoom editorial film stills", body)


def source_hero(cup):
    body = rect(0, 0, 1600, 584, "#112731") + picture(686, 0, 914, 584, cup)
    body += '<path d="M0 0H915L731 584H0Z" fill="#112731"/>'
    body += brand(65, 48, 53, PAPER)
    body += text(64, 216, "Make animation.", 76, PAPER, 770, spacing=-2)
    body += text(64, 310, "Own every frame.", 75, LIME, 770, spacing=-2)
    body += rect(65, 369, 570, 137, "#203c41", 14)
    body += text(88, 419, "Cup · vertical position", 30, PAPER, 600)
    body += '<path d="M106 475L198 475Q260 419 321 475Q366 432 423 475H566" fill="none" stroke="#8ccfc1" stroke-width="6"/>'
    for x in (106,198,321,423,566):
        body += f'<circle cx="{x}" cy="475" r="6" fill="{LIME}"/>'
    return graphic(1600, 584, "StickLoom takes a cup from keyframes to cinema", body)


def social(cup, width, height):
    middle = width // 2
    limit = min(width, height)
    shot = int(height * .60)
    y = int(height * .18)
    x = middle - int(shot * .60)
    body = rect(0, 0, width, height, "#172b30")
    body += f'<circle cx="{middle}" cy="{height*.47}" r="{height*.62}" fill="#25404a"/><circle cx="{middle}" cy="{height*.43}" r="{height*.52}" fill="#324952"/>'
    body += brand(middle - int(limit * .206), int(height*.047), int(height*.082), PAPER)
    body += rect(x-7, y-7, int(shot*1.2)+14, shot+14, "#f3e0b9", 18)
    body += picture(x, y, int(shot*1.2), shot, cup)
    slogan = int(height * .071)
    body += f'<g text-anchor="middle">{text(middle,height*.882,"Make animation.",slogan,PAPER,770,spacing=-1.5)}'
    body += text(middle,height*.954,"Own every frame.",slogan,LIME,770,spacing=-1.5) + "</g>"
    return graphic(width, height, "StickLoom with the cup from The Missing Beat", body)


def performance(rows):
    cold = median(row["cold"]["cli_seconds"] for row in rows)
    warm = median(row["warm"]["cli_seconds"] for row in rows)
    reuse = rows[0]["edited"]["reused_picture_frames"]
    frames = rows[0]["edited"]["frames"]
    duration = frames / 30
    body = rect(0, 0, 1080, 316, "#182423", 16) + text(31,52,"Lantern current",36,PAPER,760)
    for i,(label,value,color) in enumerate(
        (("Film duration",duration,"#e9dcc0"),("Median cold render",cold,LIME),("Cached export",warm,TEAL))
    ):
        y=89+48*i
        body += text(31,y+22,label,24,PAPER,600) + rect(295,y,590,21,"#334743",9)
        body += rect(295,y,590*value/duration,21,color,9)
        body += text(910,y+22,f"{value:.1f} s" if i==0 else f"{value:.2f} s",25,color,750)
    body += text(31,263,f"{reuse} of {frames} picture frames reused after editing one scene",27,LIME,650)
    body += text(32,296,"1080p at 30 fps · CPU SVG · Ryzen 5 6600H · Windows 11",20,PAPER,500)
    return graphic(1080,316,"Lantern current duration, render timings and picture reuse",body)


def revision(before, after):
    body = rect(0,0,1280,564,INK,16)
    body += text(31,61,"One new motion track",36,PAPER,750)
    for x,asset,label,accent in ((32,before,"Original",PAPER),(658,after,"With the bounce",LIME)):
        body += picture(x,86,590,367,asset)
        body += text(x,495,label,34,accent,730)
    body += text(31,540,"Same scene, same frame · “Stationery, live” from The Missing Beat",24,TEAL,500)
    return graphic(1280,564,"The original cup and the raised cup on the same animation frame",body)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("ffmpeg","media","evidence","review"):
        parser.add_argument("--"+name,required=True,type=Path)
    args=parser.parse_args()
    args.review.mkdir(parents=True,exist_ok=True)
    asset=REPO/"docs/assets"

    def write(path, markup):
        path.write_text(markup,encoding="utf-8",newline="\n")

    missing=args.media/"missing-beat/original.mp4"
    stage=still(args.ffmpeg,missing,args.review,"stage",18.6)
    portrait=still(args.ffmpeg,missing,args.review,"stage-mobile",18.6,"crop=1280:854:91:120",900)
    cup=still(args.ffmpeg,missing,args.review,"cup",1.76,"crop=747:848:926:105",840)
    toast=still(args.ffmpeg,args.media/"operation-toast/original.mp4",args.review,"toast",11.25,width=570)
    rain=still(args.ffmpeg,args.media/"version-me/original.mp4",args.review,"rain",17.16,width=520)
    write(asset/"brand/hero-dark.svg",cinema(stage))
    write(asset/"brand/hero-light.svg",cinema(stage,light=True))
    write(asset/"brand/hero-default.svg",cinema(stage))
    write(asset/"brand/hero-mobile.svg",cinema(portrait,mobile=True))
    write(args.review/"hero-cinematic.svg",cinema(stage))
    write(args.review/"hero-editorial.svg",editorial(cup,toast,rain))
    write(args.review/"hero-source-to-cinema.svg",source_hero(cup))
    write(asset/"social/github-social.svg",social(cup,1280,640))
    write(args.review/"launch-landscape.svg",social(cup,1600,900))
    write(args.review/"launch-square.svg",social(cup,1080,1080))
    write(asset/"benchmarks/rc6-render-timings.svg",performance(json.loads((asset/"benchmarks/rc6-trials.json").read_bytes())))
    if (args.evidence/"missing-beat-before.mp4").exists() and (args.evidence/"missing-beat-after.mp4").exists():
        def frame(label):
            return still(args.ffmpeg,args.evidence/("missing-beat-"+label+".mp4"),args.review,
                         "revision-"+label,16.16,"crop=824:530:8:54",760)
        write(asset/"showcase/cup-revision.svg",revision(frame("before"),frame("after")))


if __name__ == "__main__":
    main()
