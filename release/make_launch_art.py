"""Build GitHub artwork from the approved films, a verified CLI sample and RC6 receipts."""

import argparse
from base64 import b64encode
from html import escape
import json
from pathlib import Path
import re
from statistics import median
import subprocess
from tempfile import TemporaryDirectory

REPO = Path(__file__).resolve().parents[1]
LIME, INK, PAPER = "#d5ef68", "#20231f", "#f4f0e7"
CORAL, TEAL = "#ef6338", "#8ccfc1"
FONT = "Segoe UI,Arial,sans-serif"
MONO = "Consolas,monospace"
SLUGS = {"version-me": (17.16, "Version Me"), "missing-beat": (18.1, "The Missing Beat"),
         "operation-toast": (11.18, "Operation Toast"), "smallest-lighthouse": (18.91, "The Smallest Lighthouse")}


def text(x, y, value, size, color, weight=400, *, family=FONT, spacing=0):
    return (f'<text x="{x}" y="{y}" fill="{color}" font-family="{family}" font-size="{size}" '
            f'font-weight="{weight}" letter-spacing="{spacing}">{escape(value)}</text>')


def rect(x, y, w, h, fill, radius=0, stroke="none"):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{fill}" stroke="{stroke}"/>'


def graphic(width, height, title, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">'
            f'<title>{escape(title)}</title>{body}</svg>\n')


def branded_mark(x,y,size):
    source=(REPO/"src/stickloom/studio_assets/stickloom-mark.svg").read_text(encoding="utf-8")
    pieces="".join(re.findall(r"<(?:path|rect)\b[^>]*?/>",source))
    assert "#d5ef68" in pieces and "#ef6338" in pieces
    return (f'<g transform="translate({x} {y}) scale({size/180})">'
            + rect(0,0,180,180,INK,25,"#565950") + pieces + "</g>")


def picture(x,y,w,h,asset):
    return (f'<image x="{x}" y="{y}" width="{w}" height="{h}" preserveAspectRatio="xMidYMid slice" '
            f'href="data:image/jpeg;base64,{asset}"/>')


def hero(theme, stills):
    colors={
        "dark": ("#171916","#292e28","#414a3f",PAPER,LIME),
        "light": (PAPER,"#e7e0d1","#c7bbaa",INK,"#4b511f"),
        "default": ("#e7dfcb","#d5cbb3","#a69a79",INK,"#505820"),
    }
    base,panel,edge,type_,accent=colors[theme]
    body=rect(0,0,1600,600,base)
    body+=f'<path d="M37 91H1563M37 515H1563" stroke="{edge}"/>'
    body+=branded_mark(73,37,48)+text(138,69,"StickLoom",27,type_,700)
    body+=text(1118,68,"OPEN ANIMATION WORKSHOP",17,accent,650,spacing=3)
    body+=text(72,220,"Make animation.",68,type_,750,spacing=-2)
    body+=text(72,303,"Own every frame.",67,type_,750,spacing=-2)
    body+=text(76,373,"Editable scenes. Local rendering.",28,type_,500)
    body+=text(76,447,"2D ILLUSTRATION / MECHANICAL 3D",15,accent,700,spacing=2)
    body+=rect(724,113,806,371,panel,12,edge)
    body+=picture(746,134,762,329,stills["missing-beat"])
    for x in (724,1530):
        body+=f'<path d="M{x-15} 114h30m-15 -15v30 M{x-15} 484h30m-15 -15v30" stroke="{accent}"/>'
    body+=text(76,558,"01 / THE MISSING BEAT",17,accent,700,family=MONO,spacing=2)
    body+=text(1126,558,"FRAME FROM A STICKLOOM FILM",15,type_,600,spacing=2)
    return graphic(1600,600,"StickLoom open animation workshop",body)


def concepts(stills):
    root=rect(0,0,1440,954,INK)+text(44,54,"The Open Animation Workshop",37,PAPER,700)
    labels=[("A","Editorial animation workshop",PAPER,INK),("B","Cinematic developer tool","#151914",PAPER),
            ("C","From code to cinema","#293a36",PAPER)]
    for i,(letter,label,base,fg) in enumerate(labels):
        y=93+i*276
        root+=rect(32,y,1376,254,base,12,"#69675d")
        root+=branded_mark(61,y+19,47)+text(124,y+49,f"{letter}  {label}",24,fg,700)
        if letter=="A":
            root+=text(61,y+113,"Make animation.",42,fg,700)
            root+=text(61,y+160,"Own every frame.",42,fg,700)
            root+=text(62,y+210,"FRAMES / STORIES / MAKING",16,"#5a6424",700,spacing=2)
            for x,slug in zip((605,865,1125),("missing-beat","operation-toast","version-me")):
                root+=rect(x-7,y+72,252,144,"#e0d6c4",4,"#b9aa92")
                root+=picture(x,y+79,238,128,stills[slug])
        elif letter=="B":
            root+=text(61,y+121,"Own every frame.",48,fg,700)
            root+=text(63,y+169,"Animation from editable scenes.",22,TEAL,500)
            root+=f'<path d="M56 {y+196}H496" stroke="{LIME}"/>'
            root+=picture(600,y+62,773,164,stills["missing-beat"])
        else:
            root+=rect(63,y+69,513,149,"#19231f",6)
            for j,line in enumerate(['"target": "shuttle",','"property": "translate_x",','"value": 690']):
                root+=text(86,y+106+30*j,line,20,LIME,500,family=MONO)
            root+=text(605,y+160,"→",44,fg,650)
            root+=picture(680,y+72,689,145,stills["first-film"])
    return graphic(1440,954,"Three StickLoom launch concepts",root)


def social(stills):
    body=rect(0,0,1280,640,INK)+branded_mark(56,44,66)
    body+=text(142,89,"StickLoom",38,PAPER,750)
    body+=text(61,234,"Make animation.",59,PAPER,750,spacing=-1)
    body+=text(61,302,"Own every frame.",58,LIME,750,spacing=-1)
    body+=text(63,373,"Open source · Windows early access",19,PAPER,550)
    body+=rect(601,137,618,392,"#343e34",11,"#71836a")
    body+=picture(618,155,583,355,stills["missing-beat"])
    body+=text(62,580,"EDITABLE SCENES / LOCAL RENDERING",17,TEAL,650,spacing=2)
    body+=text(866,580,"FROM THE MISSING BEAT",16,PAPER,600,spacing=2)
    return graphic(1280,640,"StickLoom social preview",body)


def pipeline():
    colors=[PAPER,"#e2ebd4","#e8ddca","#c7dfdb"]
    body=rect(0,0,1280,340,INK)+text(40,58,"From JSON to film",42,PAPER,750)
    steps=[("01","Describe","Editable scenes"),("02","Validate","Format and targets"),
           ("03","Render","SVG or Blender"),("04","Deliver","MP4 + WebVTT")]
    for index,(number,heading,detail) in enumerate(steps):
        x=40+314*index
        body+=rect(x,95,258,149,colors[index],14)
        body+=text(x+18,126,number,14,"#475224",700,family=MONO)
        body+=text(x+18,175,heading,34,INK,750)
        body+=text(x+18,212,detail,20,INK,500)
        if index < 3:
            body+=text(x+270,183,"→",30,LIME,700)
    body+=text(42,298,"Optional local speech is timed to the scenes before encoding.",22,TEAL,500)
    return graphic(1280,340,"Editable JSON, validation, rendering and local export",body)


def benchmark(rows):
    timings={key:median(r[key]["cli_seconds"] for r in rows) for key in ("cold","warm","edited")}
    labels={"cold":"Cold render","warm":"Same project, cached","edited":"One scene edited"}
    body=rect(0,0,1280,425,INK)+text(43,63,"The same film, three render paths",43,PAPER,750)
    body+=text(44,104,"Lantern current  /  1080p, 30 fps  /  Median of three RC6 trials",21,TEAL,500)
    for slot,(key,value) in enumerate(timings.items()):
        y=156+slot*63
        body+=text(45,y+29,labels[key],26,PAPER,650)
        body+=rect(395,y,700,38,"#353c33",5)
        body+=rect(395,y,max(6,700*value/max(timings.values())),38,(LIME,TEAL,"#f68d6a")[slot],5)
        body+=text(1118,y+28,f"{value:.2f} s",24,PAPER,700,family=MONO)
    reuse=[r["edited"]["reused_picture_frames"] for r in rows]
    frames=rows[0]["edited"]["frames"]
    note=f"Edited render reused {min(reuse)} of {frames} frames." if min(reuse)==max(reuse) else f"Edited render reused {min(reuse)}–{max(reuse)} of {frames} frames."
    body+=text(45,385,note+"  Lower time is faster.",20,TEAL,500)
    return graphic(1280,425,"RC6 render timing bars",body)


def jpg(ffmpeg, source,time,size,out):
    subprocess.run([str(ffmpeg),"-nostdin","-loglevel","error","-y","-ss",str(time),"-i",str(source),"-frames:v","1",
                    "-vf",f"scale={size}:-2:flags=lanczos","-q:v","3",str(out)],check=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("ffmpeg","media-root","example","benchmarks","review-output"):
        parser.add_argument("--"+name,required=True,type=Path)
    args=parser.parse_args()
    root=REPO/"docs/assets"
    for group in ("brand","showcase","diagrams","benchmarks","social"):
        (root/group).mkdir(parents=True,exist_ok=True)
    args.review_output.mkdir(parents=True,exist_ok=True)
    stills={}
    with TemporaryDirectory(dir=args.review_output) as temp:
        for slug,(time,_) in SLUGS.items():
            original=args.media_root/slug/"original.mp4"
            gallery=root/"showcase"/(slug+".jpg")
            jpg(args.ffmpeg,original,time,640,gallery)
            frame=Path(temp)/f"{slug}.jpg"
            jpg(args.ffmpeg,original,time,980,frame)
            stills[slug]=b64encode(frame.read_bytes()).decode("ascii")
    example_poster=root/"showcase"/"pull-a-thread.jpg"
    jpg(args.ffmpeg,args.example,1.55,800,example_poster)
    stills["first-film"]=b64encode(example_poster.read_bytes()).decode("ascii")
    for theme in ("dark","light","default"):
        (root/"brand"/f"hero-{theme}.svg").write_text(hero(theme,stills),encoding="utf-8")
    (args.review_output/"three-concepts.svg").write_text(concepts(stills),encoding="utf-8")
    (root/"social"/"github-social.svg").write_text(social(stills),encoding="utf-8")
    (root/"diagrams"/"json-to-film.svg").write_text(pipeline(),encoding="utf-8")
    (root/"benchmarks"/"rc6-render-timings.svg").write_text(benchmark(json.loads(args.benchmarks.read_bytes())),encoding="utf-8")
    code = rect(0,0,1920,1080,INK)+branded_mark(118,101,90)
    code += text(118,313,"One line of motion.",100,PAPER,750,spacing=-2)
    code += text(122,405,"From the actual editable project",43,TEAL,550)
    code += rect(119,493,1648,396,"#303b31",24)
    data = json.loads((REPO/"examples/first-film.json").read_bytes())
    track = data["scenes"][0]["artwork"]["horizontal"]["animations"][0]
    lines = [f'"target": "{track["target"]}",',f'"property": "{track["property"]}",',
             '"keyframes": ' + json.dumps(track["keyframes"], separators=(",", ":"))]
    for index,line in enumerate(lines):
        code += text(185,602+101*index,line,44,LIME,600,family=MONO)
    (args.review_output/"source-card.svg").write_text(graphic(1920,1080,"Motion excerpt from Pull a thread",code),encoding="utf-8")
    title = rect(0,0,1920,1080,INK)+branded_mark(774,166,130)
    title += text(934,257,"StickLoom",81,PAPER,750)
    title += text(418,519,"Make animation.",126,PAPER,750,spacing=-3)
    title += text(434,663,"Own every frame.",119,LIME,750,spacing=-3)
    title += text(617,824,"EDITABLE SCENES / LOCAL RENDERING",29,TEAL,650,spacing=4)
    (args.review_output/"end-card.svg").write_text(graphic(1920,1080,"StickLoom end card",title),encoding="utf-8")


if __name__ == "__main__":
    main()
