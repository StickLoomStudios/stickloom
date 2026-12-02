"""Generate numeric and complete SVG witnesses from the qualified RC3 evaluator."""
import argparse
import json
from math import nextafter
from pathlib import Path
from random import Random
import struct

from stickloom.vector import Animation, compile_svg, value_at


PROPERTIES = ("translate_x","translate_y","rotate","scale","opacity","x","y","width","height","cx","cy",
              "rx","ry","r","x1","x2","y1","y2","stroke-dashoffset")
TRANSFORM = ("translate_x","translate_y","rotate","scale")
NONNEGATIVE = ("width","height","rx","ry","r")


def bounds(property_):
    if property_ == "scale":
        return .01, 10
    if property_ == "opacity":
        return 0,1
    if property_ in NONNEGATIVE:
        return 0,10000
    return -10000,10000


def make_track(rng,property_,variant,index):
    low,high = bounds(property_)
    interior_count = 28 if index % 43 == 0 else index % 7
    points = [0.0, *sorted(rng.sample(range(1, 997), k=interior_count)), 997]
    values = [rng.uniform(low,high) for _ in points]
    values[0] = low
    values[-1] = high
    keys = [{"at": a/997,"value":v} for a,v in zip(points,values,strict=True)]
    source = {"target":variant,"property":property_,"easing":rng.choice(("linear","smooth")),
              "repeat":opts_repeat(index),"keyframes":keys}
    return Animation.model_validate(source).model_dump()


def opts_repeat(index):
    return (1,1,2,3,6,12,20)[index%7]


def bits(number):
    return struct.pack(">d",number).hex()


def generate(output):
    rng = Random(603211)
    output.mkdir()
    with (output/"keyframes.jsonl").open("x",encoding="utf-8") as data:
        for i in range(600):
            prop = PROPERTIES[i%len(PROPERTIES)]
            track = make_track(rng,prop,"subject",i)
            repeat = track["repeat"]
            position = rng.random()
            times = [0,1,position,nextafter(1,0),nextafter(0,1),.5/repeat,1/repeat,
                     nextafter(1/repeat,0),nextafter(1/repeat,1)]
            bounds_ = [point["at"]/repeat for point in track["keyframes"][1:-1]]
            for time in [-0.0, *sorted(set(times + bounds_))]:
                local = (time*repeat)%1 if time<1 else 1
                witness = {"track":track,"time":time,"mapped_time_bits":bits(local),
                           "value_bits":bits(value_at(track,local))}
                data.write(json.dumps(witness,separators=(",",":"))+"\n")
    for orientation,(w,h) in (("horizontal",(1280,720)),("vertical",(720,1280))):
        scene = {"svg":f'<svg viewBox="0 0 {w} {h}"><g id="subject" transform="translate(10 11)">'
                 '<rect id="inside" x="0" y="0" width="25" height="20" fill="#123456" /></g></svg>',
                 "animations":[make_track(rng,prop,"subject",i+1) for i,prop in enumerate(TRANSFORM)]+
                              [make_track(rng,"height","inside",8)]}
        compiled = compile_svg(scene)
        witness = {"scene":scene,"expected":[{"at":time,"svg":compiled(time)} for time in (0,.01,.12,.5,.999,1)]}
        (output/(orientation+".json")).write_text(json.dumps(witness,indent=2)+"\n",encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    args = parser.parse_args()
    generate(args.output)


if __name__ == "__main__":
    main()
