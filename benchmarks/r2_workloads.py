"""Generate the original, longer Velocity R2 benchmark projects."""
from copy import deepcopy
import json
from math import cos, sin, tau
from pathlib import Path
import sys
from xml.sax.saxutils import escape

from stickloom.contracts import load_story
from stickloom.threed.engine.contract import load_input

EXAMPLES = Path(__file__).resolve().parents[1] / "src/stickloom/examples"


def read(name):
    return json.loads((EXAMPLES / f"{name}.json").read_bytes())


def save(folder, name, body, engine, frames, fps, voice=False):
    path = folder / f"{name}.json"
    path.write_text(json.dumps(body, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if engine == "2d":
        for orientation in ("horizontal", "vertical"):
            load_story(path, orientation)
    else:
        load_input(path)
    return {"project": path.name, "engine": engine, "frames": frames, "fps": fps, "narrated": voice}


def illustrated(folder):
    story = read("lantern-current")
    for scene in story["scenes"]:
        scene["duration_frames"] = 150
    return save(folder, "illustrated-15s", story, "2d", 450, 30)


def educational(folder):
    story = read("lantern-current")
    story["title"] = "How a floating marker reveals current"
    lines = [
        "A tide changes the height of the sea. Current is the sideways movement you can measure with a drifting marker.",
        "Pick two fixed points on the bank. Time the marker as it moves from the first point to the second.",
        "Divide that distance by the time. A thirty meter journey in ten seconds gives a speed of three meters per second.",
    ]
    for scene,line in zip(story["scenes"], lines, strict=True):
        scene["duration_frames"] = 300
        scene["line"] = line
    return save(folder, "education-30s", story, "2d", 900, 30, True)


def two_minutes(folder):
    story = read("lantern-current")
    story["title"] = "An estuary through one evening"
    scenes = story["scenes"]
    story["scenes"] = []
    titles = ["First light", "Reeds at the bank", "Into the channel", "The widening bend",
              "A narrowing reach", "Past the shoal", "At the headland", "Light across the water",
              "The tide turns", "A clear crossing", "Return to shore", "The last lantern"]
    for i,title in enumerate(titles):
        scene = deepcopy(scenes[i % len(scenes)])
        for art in scene["artwork"].values():
            art["svg"] = art["svg"].replace(escape(scene["title"]), escape(title))
            art["svg"] = art["svg"].replace("#142239", f"#{16+i:02x}{31+i:02x}{54+i:02x}")
        scene.update(title=title, duration_frames=300)
        story["scenes"].append(scene)
    return save(folder, "illustrated-120s", story, "2d", 3600, 30)


def toothed_outline(teeth=16):
    contour = []
    for i in range(teeth * 4):
        angle = tau * i / (teeth * 4)
        radius = .60 if i % 4 in (1, 2) else .49
        contour.append([round(radius*cos(angle),6), round(radius*sin(angle),6)])
    return contour


def mechanical(folder):
    story = read("cutaway-drive")
    story.update(id="timing-gearbox", title="Timing gearbox", timeline={"fps": 30, "frames": 900})
    objects = story["objects"]
    for name in ("cam","follower"):
        del objects[name]
    story["materials"]["bronze"] = {"color":"d4864a","metallic":.48,"roughness":.38}
    story["materials"]["alloy"] = {"color":"98b5be","metallic":.62,"roughness":.26}
    story["studio"]["lights"]["fill"] = {
        "position":[-2,3.4,5],"target":[0,0,.9],"power":550,"size":3,"color":"91c2ef"}
    for side,x,finish in (("drive",-.56,"brass"),("driven",.56,"bronze")):
        objects[side] = {"geometry":{"op":"extrude","outline":toothed_outline(),"depth":.22},
                         "material":finish,"transform":{"position":[x,0,.87],"rotation":[90,0,0]}}
        for row in (-1,1):
            objects[f"{side}-shaft-{row+1}"] = {
                "geometry":{"op":"cylinder","radius":.13,"length":.46},
                "material":"alloy","transform":{"position":[x,.26*row,.87],"rotation":[90,0,0]}}
    for side,x in (("left",-.93),("right",.93)):
        for row,y in ((0,-.55),(1,.55)):
            objects[f"bolt-{side}-{row}"] = {
                "geometry":{"op":"cylinder","radius":.08,"length":.1,"segments":12},
                "material":"alloy","transform":{"position":[x,y,.22]}}
    story["tracks"] = [
        {"target":side,"property":"rotation","easing":"linear",
         "keys":[{"frame":1,"value":[90,0,0]}, {"frame":900,"value":[90, sign*720,0]}]}
        for side,sign in (("drive",1),("driven",-1))
    ]
    comp = story["compositions"]["landscape"]
    comp["cameras"]["detail"] = {"position":[.85,-4,2.4],"target":[0,0,.9],"lens":48}
    comp["cameras"]["drive"] = {"position":[-3.7,-4.75,2.8],"target":[-.2,0,.84],"lens":50}
    comp["shots"] = [{"start":start,"camera":cam,"sample":start+84,"title":title}
                     for start,cam,title in [(1,"hero","The timing gearbox"),
                                             (301,"detail","Opposing rotation"),
                                             (601,"drive","A cutaway through the housing")]]
    comp["poster"] = 95
    story["compositions"]["portrait"] = deepcopy(comp)
    story["compositions"]["portrait"]["aspect"] = "9:16"
    story["profiles"]["preview"]["long_edge"] = 640
    story["profiles"]["hd"] = dict(story["profiles"]["preview"],long_edge=1280)
    story["profiles"]["full-hd"] = dict(story["profiles"]["preview"],long_edge=1920)
    return save(folder, "mechanical-30s", story, "3d", 900, 30)


def main():
    folder = Path(sys.argv[1])
    folder.mkdir()
    work = [make(folder) for make in (illustrated,educational,mechanical,two_minutes)]
    montage = {"format": "stickloom_montage_v1", "title": "Estuary and timing gearbox",
               "orientation": "horizontal", "resolution": "720p", "clips": [
                   {"engine": "2d", "project": "illustrated-15s.json", "narration": False},
                   {"engine": "3d", "project": "mechanical-30s.json", "composition": "landscape", "profile": "hd"},
                   {"engine": "2d", "project": "illustrated-15s.json", "narration": False}]}
    (folder/"mixed-60s.json").write_text(json.dumps(montage, indent=2)+"\n",encoding="utf-8")
    work.append({"project":"mixed-60s.json", "engine":"mix", "frames":1800, "fps":30, "narrated":False})
    (folder/"workloads.json").write_text(json.dumps(work,indent=2)+"\n",encoding="utf-8")


if __name__ == "__main__":
    main()
