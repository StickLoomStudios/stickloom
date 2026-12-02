"""Closed JSON contract and semantic compilation, shared by all local entry points."""
from copy import deepcopy
from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path
import re
import wave

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]

SCHEMA = json.loads((ROOT / "production.schema.json").read_text(encoding="utf-8"))
ID = re.compile(r"[a-z][a-z0-9_-]{0,47}\Z")
CAMERA_SCALARS = {"lens": (12,160), "camera_roll": (-360,360),
                  "camera_shift_x": (-1,1), "camera_shift_y": (-1,1)}
CAMERA_PROPERTIES = {"camera_position", "camera_target", *CAMERA_SCALARS}
TRANSFORM_DEFAULT = {"position": [0,0,0], "rotation": [0,0,0], "scale": [1,1,1], "visible": True}
MAX_INPUT = 2_000_000


class ContractError(ValueError):
    pass


def require(condition, where, message):
    if not condition:
        raise ContractError(f"{where}: {message}")


def keyed(pairs):
    state = {}
    for key, value in pairs:
        require(key not in state, "$", f"duplicate JSON key {key!r}")
        state[key] = value
    return state


def read_json(path, limit=MAX_INPUT):
    require(path.is_file(), str(path), "file does not exist")
    try:
        with path.open("rb") as stream:
            raw = stream.read(limit + 1)
        require(len(raw) <= limit, str(path), f"file exceeds {limit:,} bytes")
        value = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=keyed)
    except (UnicodeError, RecursionError, json.JSONDecodeError) as error:
        raise ContractError(f"{path}: invalid JSON: {error}") from error
    def finite(item, depth):
        require(depth <= 32, "$", "maximum JSON nesting depth is 32")
        if isinstance(item, float):
            require(math.isfinite(item), "$", "non-finite numeric value")
        if isinstance(item, (list, dict)):
            for child in (item.values() if isinstance(item, dict) else item):
                finite(child, depth + 1)
    finite(value, 0)
    return value


@lru_cache(maxsize=None)
def validator(definition=None):
    schema = SCHEMA if definition is None else {
        "$schema": SCHEMA["$schema"], "$defs": SCHEMA["$defs"], "$ref": f"#/$defs/{definition}"
    }
    return Draft202012Validator(schema)


def check_schema(value, definition=None, path="$"):
    def detail(error):
        if error.context and isinstance(error.instance, dict) and "op" in error.instance:
            for i, option in enumerate(SCHEMA["$defs"]["geometry"]["oneOf"]):
                if option["properties"]["op"]["const"] == error.instance["op"]:
                    for child in error.context:
                        if child.schema_path and child.schema_path[0] == i:
                            return detail(child)
            return f"unsupported geometry operation {error.instance['op']!r}"
        return error.message
    errors = validator(definition).iter_errors(value)
    first = next(errors, None)
    if first:
        at = ".".join(map(str, first.absolute_path))
        raise ContractError(f"{path}{'.'+at if at else ''}: {detail(first)}")


def sha_file(path):
    with path.open("rb") as inp:
        return hashlib.file_digest(inp, "sha256").hexdigest()


def parameter_values(rules, overrides, where):
    require(set(overrides) <= rules.keys(), where, f"unknown parameters {sorted(set(overrides)-rules.keys())}")
    result = {}
    for name, spec in rules.items():
        low, high, default = spec["min"], spec["max"], spec["default"]
        require(low <= default <= high, where, f"{name} default is outside [{low}, {high}]")
        value = overrides.get(name, default)
        require(low <= value <= high, where, f"{name} is outside [{low}, {high}]")
        result[name] = value
    return result


def substitute(value, parameters, where):
    if isinstance(value, dict):
        if "param" in value:
            require(set(value) <= {"param","scale","offset"}, where, "unknown parameter expression key")
            require(isinstance(value["param"], str) and value["param"] in parameters, where, "unknown parameter")
            scale, offset = value.get("scale", 1), value.get("offset", 0)
            require(all(type(v) in (float,int) and abs(v) <= 1000 for v in (scale,offset)), where, "invalid affine expression")
            return parameters[value["param"]] * scale + offset
        return {k: substitute(v, parameters, where) for k,v in value.items()}
    if isinstance(value, list):
        return [substitute(x, parameters, where) for x in value]
    return value


def check_key_times(keys, frames, where, *, visibility=False):
    times = [k["frame"] for k in keys]
    require(times==sorted(set(times)) and times[0]<=frames and times[-1]<=(frames if visibility else frames+1),
            where,"keys need strictly increasing in-range frames")
    require(not visibility or all(x==int(x) for x in times),where,"visibility keys require whole frames")


def ensure_geometry(geometry, where):
    op = geometry["op"]
    if op == "mesh":
        count = len(geometry["vertices"])
        for face in geometry["faces"]:
            require(max(face)<count and len(set(face))==len(face),where,"mesh face has an out-of-range or repeated vertex")
    if op in {"lathe","extrude","tube"}:
        points = geometry[{"lathe":"profile","extrude":"outline","tube":"points"}[op]]
        closed = geometry.get("closed", op=="extrude")
        require(not closed or len(points)>=3,where,"closed geometry needs three points")
        require(all(tuple(a)!=tuple(b) for a,b in zip(points,points[1:])) and (not closed or points[0]!=points[-1]),
                where,"adjacent points must differ; closing segment is implicit")
        if op == "lathe":
            require(any(radius>0 for _,radius in points),where,"lathe profile has no nonzero radius")
            require(not (closed and any(radius==0 for _,radius in points)),where,"closed lathe profile must stay off the axis")
            require(not any(a[1]==b[1]==0 for a,b in zip(points,points[1:])),where,"axis-to-axis lathe segment")
        if op == "extrude":
            area = sum(a[0]*b[1]-a[1]*b[0] for a,b in zip(points,points[1:]+points[:1]))
            require(abs(area)>1e-7,where,"extrusion outline has zero signed area")


def family_parts(family, overrides, where):
    values = parameter_values(family["parameters"], overrides, where)
    parts = {}
    for name, data in family["parts"].items():
        node = substitute(data, values, f"{where}.{name}")
        check_schema(node,"object",f"{where}.{name}")
        require(node["geometry"]["op"]!="asset",where,"nested asset references are unsupported")
        parts[name] = node
    return parts


def expand(doc):
    materials = doc.get("materials", {})
    families = doc.get("families", {})
    for ident, family in families.items():
        family_parts(family,{},f"families.{ident}")
    nodes = {}
    for ident,data in doc["objects"].items():
        node = deepcopy(data)
        geometry = node["geometry"]
        if geometry["op"] != "asset":
            nodes[ident] = node
            continue
        ref = geometry["id"]
        require(ref in families,f"objects.{ident}",f"unknown asset {ref!r}")
        require("cutters" not in node and "material" not in node,f"objects.{ident}","asset root has no geometry or material")
        nodes[ident] = {**node, "geometry":{"op":"empty"}}
        parts = family_parts(families[ref], geometry.get("parameters", {}), f"objects.{ident}")
        require(len(parts)>0, f"objects.{ident}", "asset has no parts")
        for name, part in parts.items():
            part = deepcopy(part)
            parent = part.get("parent")
            require(not parent or parent in parts,f"objects.{ident}.{name}","family parent must be another part")
            part["parent"] = f"{ident}.{parent}" if parent else ident
            for modifier in part.get("cutters", []):
                require(modifier["target"] in parts,f"objects.{ident}.{name}","family cutter must be another part")
                modifier["target"] = f"{ident}.{modifier['target']}"
            nodes[f"{ident}.{name}"] = part
    require(0<len(nodes)<=512,"objects","expanded scene needs 1–512 objects")
    for ident,node in nodes.items():
        where = f"objects.{ident}"
        g = node["geometry"]
        ensure_geometry(g,where)
        require(node.get("material") is None or node["material"] in materials,where,"unknown material")
        require(node.get("parent") is None or node["parent"] in nodes,where,"unknown parent")
        ancestors = {ident}
        parent = node.get("parent")
        while parent:
            require(parent not in ancestors and parent in nodes,where,"cyclic or missing parent")
            ancestors.add(parent)
            parent = nodes[parent].get("parent")
        require(g["op"] not in {"generator", "blend_collection"}, where, "this edition accepts data-only geometry")
        for c in node.get("cutters", []):
            target = c["target"]
            supported = {"box","cylinder","sphere","lathe","extrude","mesh"}
            require(g["op"] in supported and target in nodes and target!=ident,where,"boolean requires distinct mesh objects")
            other = nodes[target]
            require(other["geometry"]["op"] in supported and not other.get("cutters") and target not in ancestors,
                    where,"boolean operand must be a non-ancestor mesh without boolean modifiers")
            parent = other.get("parent")
            visited = {ident,target}
            while parent:
                require(parent in nodes and parent not in visited,where,"boolean operand has a cyclic or dependent parent")
                visited.add(parent)
                parent = nodes[parent].get("parent")
    return materials,nodes


def effective_tracks(doc, composition, nodes):
    frames = doc["timeline"]["frames"]
    for state, poses in doc.get("states", {}).items():
        for target, values in poses.items():
            require(target in nodes,f"states.{state}","unknown object")
            require("scale" not in values or all(.001<=v<=100 for v in values["scale"]),f"states.{state}","invalid scale")
    tracks = deepcopy(doc.get("tracks", [])) + deepcopy(composition.get("tracks", []))
    for event in doc.get("state_tracks", []):
        track={key:event[key] for key in ("target","property","easing")}
        track["keys"]=[]
        for step in event["keys"]:
            pose=doc.get("states",{}).get(step["state"],{}).get(event["target"],{})
            require(event["property"] in pose,"state_tracks","missing state, target or property")
            track["keys"].append({"frame":step["frame"],"value":pose[event["property"]]})
        tracks.append(track)
    for exp in doc.get("explosions", []):
        begin, opened, hold, closed = exp["start"], exp["open_at"], exp.get("hold_until"), exp.get("close_at")
        require(begin < opened <= frames and (hold is None or closed is not None)
                and (closed is None or opened <= (hold or opened) < closed <= frames),
                "explosions","expected start < open_at <= hold_until < close_at")
        for piece in exp["parts"]:
            ident = piece["target"]
            require(ident in nodes,"explosions","unknown object")
            home = nodes[ident].get("transform",{}).get("position",TRANSFORM_DEFAULT["position"])
            opened_pose = [a+b for a,b in zip(home,piece["offset"])]
            keys=[{"frame":begin,"value":home},{"frame":opened,"value":opened_pose}]
            if hold and hold > opened:
                keys.append({"frame":hold,"value":opened_pose})
            if closed:
                keys.append({"frame":closed,"value":home})
            tracks.append({"target":ident,"property":"position","easing":"smooth","keys":keys})
    seen = set()
    require(sum(len(t["keys"]) for t in tracks)<=12000,"tracks","maximum 12,000 keys per composition")
    for idx, t in enumerate(tracks):
        where=f"tracks[{idx}]"
        prop, ident = t["property"],t["target"]
        camera = prop in CAMERA_PROPERTIES
        require(ident in (composition["cameras"] if camera else nodes),where,"unknown target for property")
        require((ident,prop) not in seen,where,"only one track per target and property in a composition")
        seen.add((ident,prop))
        check_key_times(t["keys"],frames,where,visibility=prop=="visible")
        require(prop!="visible" or t.get("easing","step")=="step",where,"visibility uses only step easing")
        if prop=="lens":
            require("ortho" not in composition["cameras"][ident],where,"lens animation needs a perspective camera")
        for k in t["keys"]:
            v=k["value"]
            ok=(type(v) is bool if prop=="visible" else
                type(v) in (float,int) and CAMERA_SCALARS[prop][0]<=v<=CAMERA_SCALARS[prop][1] if prop in CAMERA_SCALARS else
                isinstance(v,list) and all(abs(x)<=1000 for x in v))
            require(ok,where,f"value type is incompatible with {prop}")
            require(prop!="scale" or all(.001<=x<=100 for x in v),where,"scale must stay in [.001, 100]")
    return tracks


def inclusive_range(first,last,frames,where):
    require(1<=first<=last<=frames,where,"frame range outside the timeline")


def audio_inputs(doc, source):
    audio = doc.get("audio", {})
    frames = doc["timeline"]["frames"]
    last=0
    for number,cue in enumerate(audio.get("cues", [])):
        inclusive_range(cue["start"],cue["end"],frames,f"audio.cues[{number}]")
        require(last<cue["start"],"audio.cues","cues must be sorted and nonoverlapping")
        last=cue["end"]
    result={}
    total_bytes = 0
    require(sum(len(x["text"]) for x in audio.get("cues",[])) <= 6000,"audio.cues","too much narration")
    for stem in audio.get("stems", []):
        media=stem["file"]
        require(not re.fullmatch(r"(?:con|prn|aux|nul|com[0-9]|lpt[0-9])(?:[.].*)?",
                                 Path(media).name, flags=re.I), "audio.stems", "invalid Windows media filename")
        root = source.parent
        selected = root / media
        require(not any(item.is_symlink() or item.is_junction()
                        for item in (selected, *selected.parents) if item.is_relative_to(root) and item != root),
                "audio.stems", "links in the local media directory are unsupported")
        path = selected.resolve()
        require(path.is_relative_to(source.parent) and path.is_file(),"audio.stems",f"missing or escaped package WAV {media!r}")
        size = path.stat().st_size
        if media not in result:
            total_bytes += size
        require(size <= 24_000_000 and total_bytes <= 64_000_000, "audio.stems",
                "each WAV must be at most 24 MB and total WAV media at most 64 MB")
        require(stem["start"]<=frames,"audio.stems","stem starts after the timeline")
        try:
            with wave.open(str(path),"rb") as clip:
                ok=(clip.getnchannels() in (1,2) and clip.getsampwidth()==2 and 8000<=clip.getframerate()<=96000
                    and clip.getnframes()/clip.getframerate()<=150 and clip.getnframes()>0)
                require(ok,"audio.stems","expected PCM 16-bit mono/stereo WAV at 8–96 kHz, up to 150 seconds")
        except (wave.Error,EOFError) as error:
            raise ContractError(f"audio.stems: invalid PCM WAV: {error}") from error
        result[media]={"path":str(path),"sha256":sha_file(path)}
    return result


def load_input(source, allow_media=False):
    source=source.resolve()
    if source.is_dir():
        package=source
        source=(package/"production.json").resolve()
        require(source.parent==package,str(package),"production.json must be inside the package")
    doc=read_json(source)
    check_schema(doc)
    materials,nodes=expand(doc)
    frames=doc["timeline"]["frames"]
    require(doc["compositions"] and doc["profiles"],"$","at least one composition and render profile required")
    require(doc["studio"].get("floor",{}).get("breaks",[-4,4])[0]<doc["studio"].get("floor",{}).get("breaks",[-4,4])[1],
            "studio.floor.breaks","floor gradient bounds must increase")
    colors=doc["studio"]["world"].get("color_keys")
    if colors:
        check_key_times(colors,frames,"studio.world.color_keys")
    for ident,light in doc["studio"]["lights"].items():
        where=f"studio.lights.{ident}"
        require(light["position"]!=light["target"],where,"light cannot target its position")
        if light.get("power_keys"):
            check_key_times(light["power_keys"],frames,where+".power_keys")
            require(all(0<=k["value"]<=10000 for k in light["power_keys"]),where,"animated power must be in [0, 10000] watts")
    expanded={}
    for name, layout in doc["compositions"].items():
        cameras=layout["cameras"]
        shots=layout["shots"]
        starts=[s["start"] for s in shots]
        require(starts[0]==1 and starts==sorted(set(starts)) and starts[-1]<=frames,f"compositions.{name}",
                "shots start at frame 1 and have unique, increasing in-range starts")
        for ident,camera in cameras.items():
            require(camera["position"]!=camera["target"],f"compositions.{name}.cameras.{ident}","camera cannot target its position")
        for s, stop in zip(shots,starts[1:]+[frames+1]):
            require(s["camera"] in cameras,f"compositions.{name}.shots","unknown camera")
            require(s["start"]<=s.get("sample",s["start"])<stop,f"compositions.{name}.shots","sample frame outside its shot")
        for a in layout.get("annotations",[]):
            active=a.get("range",{"start":1,"end":frames})
            inclusive_range(active["start"],active["end"],frames,"annotations")
            require(a["camera"] in cameras and (not a.get("leader") or a["leader"] in nodes),"annotations","unknown camera or leader target")
        require(layout.get("poster",1)<=frames,f"compositions.{name}.poster","outside the timeline")
        expanded[name]=dict(layout,tracks=effective_tracks(doc,layout,nodes))
    def visual_cost(node):
        g=node["geometry"]
        match g["op"]:
            case "mesh":
                return len(g["vertices"])+len(g["faces"])
            case "lathe":
                return 2*len(g["profile"])*g.get("segments",64)
            case "extrude":
                return 6*len(g["outline"])
            case "tube":
                return 16*len(g["points"])
            case "sphere":
                return 2*g.get("segments",40)*g.get("rings",20)
            case _:
                return 256
    require(sum(visual_cost(n) for n in nodes.values())<=400000,"objects","expanded geometry budget exceeded")
    for layout in expanded.values():
        changing={t["target"] for t in layout["tracks"] if t["property"] in {"lens","camera_shift_x","camera_shift_y"}}
        pins=[a.get("range",{"start":1,"end":frames}) for a in layout.get("annotations",[])
              if a.get("leader") or a["camera"] in changing]
        require(sum(p["end"]-p["start"]+1 for p in pins)<=26000,"annotations","dynamic overlay exceeds 26,000 samples")
    flow_keys=0
    for name,f in doc.get("flows",{}).items():
        inclusive_range(f["start"],f["end"],frames,f"flows.{name}")
        require(all(a!=b for a,b in zip(f["points"],f["points"][1:])),f"flows.{name}","adjacent points must differ")
        require(f.get("tube_material") is None or f["tube_material"] in materials,f"flows.{name}","unknown tube material")
        require(f.get("parent") is None or f["parent"] in nodes,f"flows.{name}","unknown flow parent")
        flow_keys+=(f["end"]-f["start"]+1)*f.get("count",5)
    require(flow_keys<=30000,"flows","directional animation exceeds 30,000 samples")
    require(sum(len(n["geometry"].get("vertices",[])) for n in nodes.values())<=100000,"objects","inline mesh budget exceeded")
    require(allow_media or not doc.get("audio", {}).get("stems"), "audio.stems",
            "use --allow-media to read WAV files under the local project folder")
    media=audio_inputs(doc,source)
    return dict(source=source,document=doc,nodes=nodes,materials=materials,media=media,compositions=expanded)
