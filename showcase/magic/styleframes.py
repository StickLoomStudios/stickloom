"""Render selected storyboard poses with the production SVG engine."""
import argparse
import json
from pathlib import Path

from stickloom.contracts import load_story
from stickloom.media import executable, run
from stickloom.vector import compile_svg


POSES = (
    ("before",0,.195,"01-first-contact"), ("before",0,.32,"02-ricochet"),
    ("before",1,.20,"03-small-dancer"), ("before",1,.92,"04-keeper-look"),
    ("before",2,.51,"05-stuck-roof"), ("before",3,.54,"06-grasp"),
    ("before",3,.89,"07-spring-taken"), ("after",0,.59,"09-shutter-opens"),
    ("after",0,.85,"10-warm-wedge"), ("after",1,.40,"11-entry"),
    ("after",2,.24,"12-dawn-perch"), ("after",2,.62,"13-two-taps"),
    ("after",3,.85,"14-brand-reveal"),
)


def render_selected(projects, output, orientation):
    output.mkdir(parents=True)
    ffmpeg = executable("ffmpeg")
    (w,h) = (1920,1080) if orientation == "horizontal" else (1080,1920)
    docs = {part:load_story(projects/f"{part}.json",orientation) for part in ("before","after")}
    receipt = []
    for part,index,position,name in POSES:
        scene = docs[part]["scenes"][index]
        art = scene["artwork"][orientation]
        svg = output/f"{name}.svg"
        svg.write_text(compile_svg(art)(position),encoding="utf-8")
        run([ffmpeg,"-nostdin","-v","error","-c:v","librsvg","-width",str(w),"-height",str(h),
             "-i",svg,"-frames:v","1","-threads","1",output/f"{name}.png"])
        receipt.append({"image":f"{name}.png","source":part+".json","scene":scene["title"],
                        "normalized_scene_time":position})
    (output/"styleframes.json").write_text(json.dumps(receipt,indent=2)+"\n",encoding="utf-8")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("projects",type=Path)
    cli.add_argument("output",type=Path)
    cli.add_argument("orientation",choices=("horizontal","vertical"),default="horizontal",nargs="?")
    args = cli.parse_args()
    render_selected(args.projects,args.output,args.orientation)


if __name__ == "__main__":
    main()
