"""Generate the editable StickLoom RC3 projects for Save Me a Seat."""
import argparse
import json
from math import cos, pi, sin
from pathlib import Path

from showcase.illustration import scene, story
from showcase.mechanical import box, camera, compositions, cylinder, gear, item, mat, production, track
from showcase.magic.shots import SHOTS, illustration


def latch():
    materials = {"case":mat("354459",.66,.16),"paint":mat("26314a",.72,.12),
                 "rim":mat("617384",.38,.46),"brass":mat("cb8d4d",.39,.44),
                 "ink":mat("192436",.59,.12),"salt":mat("f3d09a",.48,.23),
                 "ceramic":mat("8e5960",.58,.16)}
    objects = {
        "wall":item(box([17,14,.14],.065),"case",(0,0,-.59)),
        "backing":item(box([5.8,4.6,.4],.16),"paint",(0,0,-.25)),
        "base":item(cylinder(1.64,.32,80),"rim",(0,0,-.12)),
        "well":item(cylinder(1.51,.22,84),"ink",(0,0,.03)),
        "wheel":item(gear(16,1.08,.10),"brass",(0,0,.25)),
        "boss":item(cylinder(.37,.26,56),"ceramic",(0,0,.43),parent="wheel"),
        "slot-a":item(box([.50,.14,.024],.02),"ink",(0,0,.29),parent="boss"),
        "slot-b":item(box([.15,.36,.025],.025),"ink",(0,0,.30),parent="boss"),
        "spindle":item({"op":"empty"},None,(0,0,2.8)),
        "pin":item(box([.17,.17,.47],.032),"brass",(0,0,-.27),parent="spindle"),
        "bridge":item(box([.98,.17,.13],.041),"brass",(0,0,.15),parent="spindle"),
        "right-handle":item(cylinder(.27,.14,56),"brass",(.42,0,.20),parent="spindle"),
        "left-handle":item(cylinder(.27,.14,56),"brass",(-.42,0,.20),parent="spindle"),
        "left-dimple":item(cylinder(.139,.02,48),"ink",(-.42,0,.28),parent="spindle"),
        "right-dimple":item(cylinder(.139,.02,48),"ink",(.42,0,.28),parent="spindle"),
        "guide":item(box([.24,3.85,.15],.039),"case",(1.53,.28,.065)),
        "latch":item(box([.19,3.21,.16],.024),"rim",(1.26,.65,.25)),
        "latch-tab":item(box([.60,.31,.13],.04),"ceramic",(.12,-.82,.08),parent="latch"),
    }
    for i in range(8):
        angle = i*pi/4 + pi/8
        x,y = 1.43*cos(angle),1.43*sin(angle)
        objects[f"rivet-{i}"] = item(cylinder(.067,.045,24),"salt",(x,y,.18))
    for i,x in enumerate((-2.48,2.48)):
        for j,y in enumerate((-1.97,1.97)):
            objects[f"corner-{i}-{j}"] = item(cylinder(.12,.10,22),"rim",(x,y,.04))
    pitch = 2*pi*1.08/16
    for i in range(8):
        profile = {"op":"extrude","outline":[[-.1,-.18],[-.235,-.085],[-.235,.085],[-.1,.18]],
                   "depth":.13,"bevel":.008}
        objects[f"rack-tooth-{i}"] = item(profile,"rim",(0,(i-3.9)*pitch,0),parent="latch")
    spin = ((1,[0,0,8]),(45,[0,0,8]),(50,[0,0,8]),(74,[0,0,-46]),(84,[0,0,-50]),(90,[0,0,-50]))
    tracks = [track("spindle","position",((1,[0,0,2.8]),(17,[0,0,2.3]),(38,[0,0,.98]),
                    (46,[0,0,.91]),(90,[0,0,.91]))),
              track("spindle","rotation",spin),track("wheel","rotation",spin),
              track("latch","position",((1,[1.26,.65,.25]),(50,[1.26,.65,.25]),(74,[1.26,-.368,.25]),
                                       (84,[1.26,-.444,.25]),(90,[1.26,-.444,.25])))]
    frames = 90
    layouts = compositions(
        {"macro":camera((.15,-4.7,8.6),(0,0,.64),47)},
        [(1,"macro",61,"The brass spring takes the load")],[],61,
        {"macro":camera((.15,-6.7,10.1),(0,0,.78),42)},frames)
    cut = production("seat-latch","The latch","Brass meets a painted-steel shutter release.",3,objects,materials,tracks,
                     layouts,[])
    cut["profiles"] = {"preview":{"long_edge":640,"samples":4,"crf":18,"narration":False},
                       "master":{"long_edge":1920,"samples":10,"crf":16,"narration":False}}
    cut["studio"] = {"world":{"color":"35415e","strength":.38},
                     "lights":{"key":{"position":[-3,-4,6],"target":[0,0,0],"power":1320,"size":4.5,"color":"edcc9a"},
                               "edge":{"position":[5,4,3],"target":[0,0,0],"power":830,"size":2.9,"color":"9eafdb"},
                               "fill":{"position":[0,-1,7],"target":[0,0,0],"power":110,"size":5.5,"color":"f6e3ca"}}}
    return cut


def story_part(indices):
    shots = []
    for index in indices:
        title, action, duration, _ = SHOTS[index]
        shots.append(scene(title,action,duration,lambda w,h,i=index: illustration(i,w,h)))
    return story("Save Me a Seat","A rooftop keeper gives a treasured wind-up toy to shelter a living bird.",shots,fiction=True)


def write_json(folder, filename, data):
    (folder/filename).write_text(json.dumps(data,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")


def generate(folder):
    folder.mkdir(parents=True,exist_ok=False)
    write_json(folder,"before.json",story_part(range(4)))
    write_json(folder,"latch.json",latch())
    write_json(folder,"after.json",story_part(range(5,9)))
    for orientation,layout in (("horizontal","landscape"),("vertical","portrait")):
        for resolution,profile in (("360p","preview"),("1080p","master")):
            montage = {"format":"stickloom_montage_v1","title":"Save Me a Seat","orientation":orientation,
                       "resolution":resolution,"clips":[
                           {"engine":"2d","project":"before.json","narration":False},
                           {"engine":"3d","project":"latch.json","composition":layout,"profile":profile},
                           {"engine":"2d","project":"after.json","narration":False}]}
            write_json(folder,f"{layout}-{profile}.json",montage)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory",type=Path)
    args = cli.parse_args()
    generate(args.directory)


if __name__ == "__main__":
    main()
