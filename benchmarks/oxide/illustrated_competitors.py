"""Generate an original, matched illustrated benchmark for four rendering systems."""
import argparse
import json
from pathlib import Path
from random import Random
import shutil
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import competitor_fixture as rail


WIDTH,HEIGHT = rail.WIDTH,rail.HEIGHT
STOPS = list(rail.STOPS)
SKY = ("#101a33","#524765")
WATER = ("#466076","#1a2e47")


def illustration():
    rng = Random(802421)
    rects,paths,circles = [],[],[]
    for i in range(85):
        x,y = rng.randrange(5,WIDTH),rng.randrange(2,249)
        circles.append((x,y,rng.choice((.7,1.05,1.6)),rng.choice(("#8795af","#9599ae","#d2bccc"))))
    for i,(floor,ink) in enumerate(((312,"#414766"),(332,"#343d58"),(348,"#27354f"))):
        x=-52
        while x<WIDTH:
            width = rng.randrange(49,109)
            rise = rng.randrange(24+(i*9),116+(i*12))
            y = floor-rise
            rects.append((x,y,width,rise,ink))
            if i:
                for row in range(3, min(8,int(rise/13))):
                    for k in range(12,width-5,15):
                        if rng.random()<.51:
                            rects.append((x+k,y+row*13,4,7,rng.choice(("#645a70","#826477","#aa756a"))))
            x += width+rng.randrange(2,11)
    for i in range(150):
        y=rng.randrange(393,692)
        x=rng.randrange(WIDTH)
        rects.append((x,y,rng.randrange(4,48),rng.choice((1,2,3)),
                      rng.choice(("#344d65","#496078","#53677f","#2c445c"))))
    paths.extend((
        ("M0 371 L1280 371 L1280 393 L0 400Z","#263144"),
        ("M0 362 L1280 362 L1280 374 L0 379Z","#526176"),
        ("M49 643 C306 589 637 590 931 634 L1280 704 L1280 720 L0 720Z","#17283c"),
        ("M0 703 Q166 651 454 670 Q752 693 925 720 H0Z","#182437"),
        ("M1100 647 L1280 604 L1280 720 H1123Z","#25334b"),
    ))
    for x in range(40,WIDTH,44):
        rects.append((x,378,6,27,"#3a475d"))
    return {"rects":rects,"paths":paths,"circles":circles}


def gradient(identifier, colors, first, last):
    return (f'<linearGradient id="{identifier}" gradientUnits="userSpaceOnUse" x1="0" x2="0" y1="{first}" y2="{last}">'
            f'<stop offset="0" stop-color="{colors[0]}"/><stop offset="1" stop-color="{colors[1]}"/></linearGradient>')


def tram(x):
    return (f'<g id="tram" transform="translate({x} 0)">'
            '<path d="M-83 335 L-56 301 L54 301 L84 325 L84 370 H-83Z" fill="#64788a"/>'
            '<rect x="-80" y="337" width="160" height="26" fill="#444c62"/>'
            '<rect x="-76" y="314" width="29" height="24" fill="#a2a7aa"/>'
            '<rect x="47" y="314" width="30" height="24" fill="#a2a7aa"/>'
            '<rect x="-28" y="305" width="56" height="66" fill="#e6bd67"/>'
            '<circle cx="-54" cy="370" r="8" fill="#253144"/><circle cx="52" cy="370" r="8" fill="#253144"/>'
            '</g>')


def svg(art,x):
    rules = '<defs>'+gradient("sky",SKY,0,350)+gradient("water",WATER,350,720)+'</defs>'
    inner = (
        '<rect x="0" y="0" width="1280" height="352" fill="url(#sky)"/>'
        '<rect x="0" y="350" width="1280" height="370" fill="url(#water)"/>'
    )
    inner += "".join(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{c}"/>' for cx,cy,r,c in art["circles"])
    inner += "".join(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{c}"/>' for x,y,w,h,c in art["rects"])
    inner += "".join(f'<path d="{p}" fill="{c}"/>' for p,c in art["paths"])
    return f'<svg viewBox="0 0 1280 720" width="1280" height="720" xmlns="http://www.w3.org/2000/svg">{rules}{inner}{tram(x)}</svg>'


def canvas_source(art):
    return f'''const art={json.dumps(art,separators=(",",":"))};
let paths;
export function drawNight(ctx,x) {{
  paths ??= art.paths.map(([p,c])=>[new Path2D(p),c]);
  for(const [first,last,top,bottom] of [[0,350,"{SKY[0]}","{SKY[1]}"],[350,720,"{WATER[0]}","{WATER[1]}"]]) {{
    const gradient=ctx.createLinearGradient(0,first,0,last);
    gradient.addColorStop(0,top); gradient.addColorStop(1,bottom);
    ctx.fillStyle=gradient; ctx.fillRect(0,first,1280,last-first+1);
  }}
  for(const [cx,cy,r,c] of art.circles) {{
    ctx.fillStyle=c; ctx.beginPath();ctx.arc(cx,cy,r,0,2*Math.PI);ctx.fill();
  }}
  for(const [x,y,w,h,c] of art.rects) {{ctx.fillStyle=c;ctx.fillRect(x,y,w,h);}}
  for(const [p,c] of paths) {{ctx.fillStyle=c;ctx.fill(p);}}
  ctx.save();ctx.translate(x,0);
  ctx.fillStyle="#64788a";ctx.fill(new Path2D("M-83 335 L-56 301 L54 301 L84 325 L84 370 H-83Z"));
  ctx.fillStyle="#444c62";ctx.fillRect(-80,337,160,26);
  ctx.fillStyle="#a2a7aa";ctx.fillRect(-76,314,29,24);ctx.fillRect(47,314,30,24);
  ctx.fillStyle="#e6bd67";ctx.fillRect(-28,305,56,66);
  ctx.fillStyle="#253144";
  for(const cx of [-54,52]){{ctx.beginPath();ctx.arc(cx,370,8,0,2*Math.PI);ctx.fill();}}
  ctx.restore();
}}
'''


def build(root):
    art=illustration()
    rail.stickloom(root)
    rail.hyperframes(root)
    (root/"explainroo").mkdir(exist_ok=True)
    rail.explainroo(root)
    (root/"motion-canvas").mkdir(exist_ok=True)
    rail.motion_canvas(root)
    path=root/"rail-project.json"
    project=json.loads(path.read_bytes())
    project["title"]="Night crossing"
    project["summary"]="An original layered city and elevated tram under a violet evening sky."
    for i,scene in enumerate(project["scenes"]):
        scene["title"]=f"Night crossing, part {i+1}"
        scene["line"]="The tram carries its light across the evening city."
        scene["artwork"]["horizontal"]["svg"]=svg(art,0)
        scene["artwork"]["horizontal"]["animations"][0]["target"]="tram"
    path.write_text(json.dumps(project,indent=2)+"\n",encoding="utf-8")

    hyper=root/"hyperframes/rail/index.html"
    document=hyper.read_text(encoding="utf-8")
    start,end=document.index("<svg"),document.index("</svg>")+6
    document=document[:start]+svg(art,STOPS[0])+document[end:]
    document=document.replace('attr:{x:612}','attr:{transform:"translate(640 0)"}').replace(
        'attr:{x:1042}','attr:{transform:"translate(1070 0)"}')
    document=document.replace('"#carrier"','"#tram"')
    hyper.write_text(document,encoding="utf-8")

    explain=root/"explainroo/rail"
    settings=json.loads((explain/"video.json").read_bytes())
    settings["title"]="Night crossing"
    (explain/"video.json").write_text(json.dumps(settings,indent=2)+"\n",encoding="utf-8")
    (explain/"scenes.js").write_text(canvas_source(art)+'''
const stops=[210,640,1070];
function draw(scene,i) {
  scene.draw({at:0,dur:224/30,enter:"none",x:0,y:0},(ctx,life)=>{
    drawNight(ctx,stops[i]+life.p*(stops[i+1]-stops[i]));
  });
}
export default {first:s=>draw(s,0),second:s=>draw(s,1)};
''',encoding="utf-8")

    motion=root/"motion-canvas/src"
    (motion/"night-paint.js").write_text(canvas_source(art),encoding="utf-8")
    (motion/"scene.tsx").write_text('''
import {makeScene2D, Node} from "@motion-canvas/2d";
import {createSignal, linear, waitFor} from "@motion-canvas/core";
import {drawNight} from "./night-paint.js";
export default makeScene2D(function* (view) {
  const x=createSignal(210);
  class Night extends Node {
    protected draw(context: CanvasRenderingContext2D) {
      context.save();
      context.translate(-640,-360);
      drawNight(context,x());
      context.restore();
    }
  }
  view.add(<Night/>);
  yield* x(640,224/30,linear);
  yield* waitFor(1/30);
  yield* x(1070,224/30,linear);
  yield* waitFor(1/30);
});
''',encoding="utf-8")
    manifest={"name":"Night crossing","size":[WIDTH,HEIGHT],"fps":30,"frames":450,
              "rectangles":len(art["rects"]),"circles":len(art["circles"]),"paths":len(art["paths"]),
              "gradients":2,"motion_endpoints":STOPS,
              "art":"Original deterministic paths, boxes, circles and gradients. No external assets."}
    (root/"illustrated-workload.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("isolated_tools",type=Path)
    args=cli.parse_args()
    build(args.isolated_tools.resolve(strict=True))


if __name__=="__main__":
    main()
