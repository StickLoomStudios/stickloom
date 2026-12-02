"""Blender-only interpreter for a validated, host-written compilation plan."""
import argparse
from bisect import bisect_right
import json
import math
from pathlib import Path
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from library.flow import signal
from library.materials import noise_finish, rgb, surface
from library.primitives import bevel, box, cylinder, mesh, tube
from library.rigging import empty, key, profile_action
from library.studio import area, camera, stage, text, world

INTERPOLATION = {"smooth":"BEZIER", "linear":"LINEAR", "step":"CONSTANT"}


def extrusion(name, g, material):
    polygon = g["outline"]
    area2 = sum(a[0]*b[1]-a[1]*b[0] for a,b in zip(polygon, polygon[1:]+polygon[:1]))
    if area2 < 0:
        polygon = list(reversed(polygon))
    n = len(polygon)
    h = g["depth"]/2
    verts = [(x,y,z) for z in (-h,h) for x,y in polygon]
    faces = [tuple(reversed(range(n))),tuple(range(n,n*2))]
    for i in range(n):
        j = (i+1)%n
        faces.append((i,j,n+j,n+i))
    obj = mesh(name,verts,faces,material)
    return bevel(obj,g["bevel"]) if g.get("bevel") else obj


def lathe(name, g, material):
    profile = g["profile"]
    closed = g.get("closed",False)
    # The normal convention is outward for an ascending outer wall.
    if closed:
        area2 = sum(a[1]*b[0]-a[0]*b[1] for a,b in zip(profile,profile[1:]+profile[:1]))
        if area2 < 0:
            profile = list(reversed(profile))
    elif profile[0][0] > profile[-1][0]:
        profile = list(reversed(profile))
    n = g.get("segments",64)
    vertices, faces, rings = [], [], []
    angles = [(math.cos(i*math.tau/n), math.sin(i*math.tau/n)) for i in range(n)]
    for z,r in profile:
        offset = len(vertices)
        vertices.extend((r*x,r*y,z) for x,y in angles) if r else vertices.append((0,0,z))
        rings.append(list(range(offset,len(vertices))))
    pairs = zip(rings, rings[1:]+(rings[:1] if closed else []))
    for a,b in pairs:
        for i in range(n):
            j = (i+1)%n
            if len(a)==1:
                face=(a[0],b[j],b[i])
            elif len(b)==1:
                face=(a[i],a[j],b[0])
            else:
                face=(a[i],a[j],b[j],b[i])
            faces.append(face)
    if not closed:
        if len(rings[0])>1:
            faces.append(tuple(reversed(rings[0])))
        if len(rings[-1])>1:
            faces.append(tuple(rings[-1]))
    obj = mesh(name,vertices,faces,material,g.get("smooth",True))
    for index,poly in enumerate(obj.data.polygons):
        if index >= len(faces)-(int(not closed and len(rings[0])>1)+int(not closed and len(rings[-1])>1)):
            poly.use_smooth=False
    return obj


def fonts():
    # Fresh Blender sessions register the built-in font on first use.
    sample = bpy.data.curves.new("StickLoom Built-in Font", "FONT")
    builtin = sample.font
    bpy.data.curves.remove(sample)
    return {name: builtin for name in ("builtin", "ui", "semibold")}


def build_material(ident, spec):
    emission = spec.get("emission",{})
    mat = surface(ident,spec["color"],spec.get("roughness",.36),spec.get("metallic",0),
                  spec.get("coat",0),emission.get("color"),emission.get("strength",0))
    p = mat.node_tree.nodes.get("Principled BSDF")
    p.inputs["Transmission Weight"].default_value = spec.get("transmission",0)
    p.inputs["IOR"].default_value = spec.get("ior",1.45)
    grain = spec.get("grain")
    if grain:
        noise_finish(mat,grain["low"],grain["high"],grain["scale"],grain.get("stretch",[1,1,1]),
                     grain.get("roughness",[.26,.44]),grain.get("bump",.008))
    return mat


def geometry(name, g, material, font_set):
    op = g["op"]
    if op == "empty":
        return empty(name)
    if op=="box":
        return box(name,(0,0,0),g["size"],material,g.get("bevel",.035))
    if op=="cylinder":
        h = g["length"]/2
        return cylinder(name,(0,0,-h),(0,0,h),g["radius"],material,g.get("segments",64),g.get("bevel",.01))
    if op=="sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(segments=g.get("segments",40),ring_count=g.get("rings",20),radius=g["radius"])
        obj = bpy.context.object
        obj.name = name
        obj.data.materials.append(material)
        for face in obj.data.polygons:
            face.use_smooth = True
        return obj
    if op=="lathe":
        return lathe(name,g,material)
    if op=="mesh":
        obj=mesh(name,g["vertices"],g["faces"],material,g.get("smooth",False))
        return bevel(obj,g["bevel"]) if g.get("bevel") else obj
    if op=="extrude":
        return extrusion(name,g,material)
    if op=="tube":
        return tube(name,g["points"],g["radius"],material,g.get("closed",False))
    if op=="text":
        obj=text(name,g["text"],(0,0,0),g["size"],material)
        obj.rotation_euler=(0,0,0)
        obj.data.font=font_set[g.get("font","ui")]
        obj.data.align_x=g.get("align","LEFT")
        obj.data.extrude=g.get("depth",0)
        return obj
    raise ValueError(f"{name}: unsupported compiled operation {op!r}")


def animated_values(item, interface, times, easing):
    key(item,interface,times)
    for curve in item.animation_data.action.fcurves:
        if curve.data_path==interface:
            for point in curve.keyframe_points:
                point.interpolation=INTERPOLATION[easing]
                point.handle_left_type="AUTO_CLAMPED"
                point.handle_right_type="AUTO_CLAMPED"


def visible(item, intervals):
    inverted = [(f,not state) for f,state in intervals]
    if len(inverted) == 1:
        item.hide_render=inverted[0][1]
        item.hide_viewport=inverted[0][1]
        return
    for prop in ("hide_render","hide_viewport"):
        animated_values(item,prop,inverted,"step")


def interval(first,last,frames):
    return ([(1,False)] if first>1 else []) + [(first,True)] + ([(last+1,False)] if last<frames else [])


def own_visibility(nodes,tracks):
    states = {name:[(1,data.get("visible",True))] for name,data in nodes.items()}
    for track in tracks:
        if track["property"]=="visible":
            states[track["target"]]=[(k["frame"],k["value"]) for k in track["keys"]]
    return states


def inherited_visibility(ident,nodes,states,extra=None):
    chains = [extra] if extra else []
    while ident:
        chains.append(states[ident])
        ident=nodes[ident].get("parent")
    times = sorted({1,*(f for seq in chains for f,_ in seq)})
    result=[]
    for f in times:
        v=all(seq[max(0,bisect_right([t for t,_ in seq],f)-1)][1] for seq in chains)
        if not result or result[-1][1]!=v:
            result.append((f,v))
    return result


def build_node_graph(nodes, materials, font_set, tracks):
    objects={}
    for name,node in nodes.items():
        obj = geometry(name,node["geometry"],materials.get(node.get("material"),materials["_fallback"]),font_set)
        obj["Production id"] = name
        objects[name]=obj
    states=own_visibility(nodes,tracks)
    for name,node in nodes.items():
        obj=objects[name]
        if node.get("parent"):
            obj.parent=objects[node["parent"]]
        transform=node.get("transform",{})
        obj.location=transform.get("position",(0,0,0))
        obj.rotation_euler=tuple(math.radians(x) for x in transform.get("rotation",(0,0,0)))
        obj.scale=transform.get("scale",(1,1,1))
        visibility=inherited_visibility(name,nodes,states)
        visible(obj,visibility)
        for c in node.get("cutters",[]):
            mod=obj.modifiers.new(c["operation"]+" "+c["target"],"BOOLEAN")
            mod.operation=c["operation"].upper()
            mod.solver="EXACT"
            mod.object=objects[c["target"]]
    return objects,states


def camera_graph(scene, layout):
    cameras, targets, dollies = {}, {}, {}
    roll_tracks={t["target"] for t in layout["tracks"] if t["property"]=="camera_roll"}
    for name, settings in layout["cameras"].items():
        obj=camera(scene,settings["position"],settings["target"],lens=settings.get("lens",48),
                   scale=settings.get("ortho"),shift=settings.get("shift_x",0))
        obj.name="camera / "+name
        obj.data.shift_y=settings.get("shift_y",0)
        target=empty("look target / "+name)
        target.location=settings["target"]
        dolly=obj
        if settings.get("roll") or name in roll_tracks:
            dolly=empty("dolly / "+name)
            dolly.location=obj.location
            obj.parent=dolly
            obj.location=(0,0,0)
            obj.rotation_euler=(0,0,math.radians(settings.get("roll",0)))
        constraint=dolly.constraints.new("TRACK_TO")
        constraint.target=target
        constraint.track_axis="TRACK_NEGATIVE_Z"
        constraint.up_axis="UP_Y"
        cameras[name]=obj
        targets[name]=target
        dollies[name]=dolly
    for shot in layout["shots"]:
        marker=scene.timeline_markers.new(shot["title"],frame=shot["start"])
        marker.camera=cameras[shot["camera"]]
    scene.camera=cameras[layout["shots"][0]["camera"]]
    return cameras,targets,dollies


def apply_tracks(tracks,objects,cameras,targets,dollies):
    optics={"lens":"lens","camera_shift_x":"shift_x","camera_shift_y":"shift_y"}
    transforms={"position":"location","rotation":"rotation_euler","scale":"scale"}
    for track in tracks:
        prop, ident = track["property"],track["target"]
        if prop=="visible":
            continue
        if prop=="camera_roll":
            item,interface = cameras[ident],"rotation_euler"
            for k in track["keys"]:
                item.rotation_euler.z=math.radians(k["value"])
                item.keyframe_insert(data_path=interface,index=2,frame=k["frame"])
            profile_action(item,interpolation=INTERPOLATION[track.get("easing","smooth")])
            continue
        if prop in optics:
            item,interface=cameras[ident].data,optics[prop]
        elif prop in {"camera_position","camera_target"}:
            item,interface=(dollies if prop=="camera_position" else targets)[ident],"location"
        else:
            item,interface=objects[ident],transforms[prop]
        times=[]
        for k in track["keys"]:
            v=k["value"]
            times.append((k["frame"],tuple(math.radians(x) for x in v) if prop=="rotation" else v))
        animated_values(item,interface,times,track.get("easing","smooth"))


def configure_studio(scene,spec):
    world(scene,spec["world"]["color"],spec["world"]["strength"])
    if spec["world"].get("color_keys"):
        tree=scene.world.node_tree
        channel=tree.nodes.get("Background").inputs["Color"]
        for k in spec["world"]["color_keys"]:
            channel.default_value=(*rgb(k["value"]),1)
            channel.keyframe_insert(data_path="default_value",frame=k["frame"])
        profile_action(tree)
    f=spec.get("floor")
    if f:
        stage("Studio floor",f["colors"],z=f.get("z",-.03),breaks=f.get("breaks",(-4,4)))
    for name,l in spec["lights"].items():
        light=area(name,l["position"],l["target"],l["power"],l["size"],l.get("short"),l.get("color","ffffff"),l.get("shadows",True))
        if l.get("power_keys"):
            animated_values(light.data,"energy",[(k["frame"],k["value"]) for k in l["power_keys"]],"smooth")
    scene.view_settings.view_transform="AgX"
    scene.view_settings.look={"high":"AgX - Medium High Contrast","low":"AgX - Medium Low Contrast","medium":"None"}[spec.get("contrast","high")]
    scene.view_settings.exposure=spec.get("exposure",0)


def arrow(name, size, material):
    s=size
    verts=[(.82*s,0,0),(-.44*s,.53*s,0),(-.25*s,0,0),(-.44*s,-.53*s,0)]
    return mesh(name,verts,[(0,1,2,3)],material)


def build_flow(name, f, scene, objects, materials, nodes, states):
    points=[Vector(p) for p in f["points"]]
    if f.get("direction",1)<0:
        points.reverse()
    lengths=[0.0]
    for a,b in zip(points,points[1:]):
        lengths.append(lengths[-1]+(b-a).length)
    parent=f.get("parent")
    visibility=inherited_visibility(parent,nodes,states,interval(f["start"],f["end"],scene.frame_end))
    if f.get("tube_material"):
        rail=tube(name+" / path",points,f["radius"],materials[f["tube_material"]])
        rail.parent=objects.get(parent)
        visible(rail,visibility)
    ink=signal(name+" / marker",f["color"],1.05)[0]
    count=f.get("count",5)
    for number in range(count):
        obj=arrow(name+" / direction",f.get("marker_size",.18),ink)
        obj.parent=objects.get(parent)
        positions, rotations, scales = [], [], []
        for frame in range(f["start"],f["end"]+1):
            portion=((frame-f["start"])/f["travel_frames"]+number/count)%1
            distance=portion*lengths[-1]
            segment=min(len(points)-2,bisect_right(lengths,distance)-1)
            va,vb=points[segment:segment+2]
            q=(distance-lengths[segment])/(lengths[segment+1]-lengths[segment])
            direction=(vb-va).normalized()
            # Arrow lies on the local XY plane of the flow. An XY projection defines its heading.
            p=va.lerp(vb,q)+Vector((0,0,f["radius"]+.007))
            size=max(.14,min(1,portion*35,(1-portion)*35))
            positions.append((frame,p))
            rotations.append((frame,(0,0,math.atan2(direction.y,direction.x))))
            scales.append((frame,(size,size,size)))
        for prop,items in (("location",positions),("rotation_euler",rotations),("scale",scales)):
            animated_values(obj,prop,items,"step")
        visible(obj,visibility)


def screen_plane(scene,camera_obj,depth):
    corners=camera_obj.data.view_frame(scene=scene)
    factor=1 if camera_obj.data.type=="ORTHO" else depth/abs(corners[0].z)
    left,right=min(c.x for c in corners),max(c.x for c in corners)
    bottom,top=min(c.y for c in corners),max(c.y for c in corners)
    return (right-left)*factor,(top-bottom)*factor,left*factor,bottom*factor


def build_annotation(a, scene, cameras, objects, font_set, variable_lens):
    cam=cameras[a["camera"]]
    first,last=(1,scene.frame_end) if "range" not in a else (a["range"]["start"],a["range"]["end"])
    ink=signal("Annotation / "+a["text"],a["color"],1.05)[0]
    depth=1.18
    scene.frame_set(first)
    width,height,left,bottom=screen_plane(scene,cam,depth)
    x,y=a["screen"]
    pos=lambda w,h,l,b: (l+x*w,b+y*h,-depth)
    item=text(a["text"],a["text"],pos(width,height,left,bottom),a["size"]*width,ink)
    item.parent=cam
    item.rotation_euler=(0,0,0)
    item.data.font=font_set[a.get("font","semibold")]
    item.data.align_x=a.get("align","LEFT")
    visible(item,interval(first,last,scene.frame_end))
    leader=tube("Leader / "+a["text"],[(0,0,-depth-.009),(.1,.1,-depth-.009)],width*.0011,ink) if a.get("leader") else None
    if leader:
        leader.parent=cam
        visible(leader,interval(first,last,scene.frame_end))
    if variable_lens or leader:
        for frame in range(first,last+1):
            scene.frame_set(frame)
            w,h,l,b=screen_plane(scene,cam,depth)
            if variable_lens:
                ratio=w/width
                item.location=pos(w,h,l,b)
                item.scale=(ratio,ratio,ratio)
                for prop in ("location","scale"):
                    item.keyframe_insert(data_path=prop,frame=frame)
            if leader:
                target=objects[a["leader"]].matrix_world.translation
                anchor=world_to_camera_view(scene,cam,target)
                points=leader.data.splines[0].points
                origin=pos(w,h,l,b)
                end=(l+anchor.x*w,b+anchor.y*h,-depth-.009)
                for point,xyz in zip(points,((origin[0],origin[1]-.018*h,-depth-.009),end)):
                    point.co=(*xyz,1)
                    point.keyframe_insert(data_path="co",frame=frame)
        if leader:
            profile_action(leader.data,interpolation="LINEAR")
        if variable_lens:
            for curve in item.animation_data.action.fcurves:
                if curve.data_path in {"location","scale"}:
                    for point in curve.keyframe_points:
                        point.interpolation="LINEAR"


def main():
    p=argparse.ArgumentParser()
    p.add_argument("plan",type=Path)
    p.add_argument("blend",type=Path)
    p.add_argument("--render-to", type=Path)
    args=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    plan=json.loads(args.plan.read_text(encoding="utf-8"))
    if plan.get("compiled_format")!="stickloom_3d_compiled_v1":
        raise ValueError("Expected a host-validated StickLoom 3D V1 compilation plan")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.name=plan["id"]+" / "+plan["composition_id"]
    scene["StickLoom specification"]="stickloom_3d_v1"
    scene["StickLoom input fingerprint"]=plan["fingerprint"]
    scene.render.engine="BLENDER_EEVEE_NEXT"
    scene.render.resolution_x,scene.render.resolution_y=plan["size"]
    scene.render.resolution_percentage=100
    scene.render.fps=plan["timeline"]["fps"]
    scene.frame_end=plan["timeline"]["frames"]
    scene.eevee.taa_render_samples=plan["samples"]
    for prop,value in plan.get("shadows",{}).items():
        setattr(scene.eevee,{"shadow_rays":"shadow_ray_count","shadow_steps":"shadow_step_count"}[prop],value)
    scene.render.image_settings.file_format="PNG"
    scene.render.image_settings.color_mode="RGB"
    scene.render.image_settings.compression=12
    configure_studio(scene,plan["studio"])
    font_set=fonts()
    layout=plan["composition"]
    materials={name:build_material(name,spec) for name,spec in plan["materials"].items()}
    materials["_fallback"]=surface("Studio neutral","aaa9a0")
    nodes=plan["nodes"]
    objects,states=build_node_graph(nodes,materials,font_set,layout["tracks"])
    cameras,targets,dollies=camera_graph(scene,layout)
    apply_tracks(layout["tracks"],objects,cameras,targets,dollies)
    for name, flow in plan["flows"].items():
        build_flow(name,flow,scene,objects,materials,nodes,states)
    lens_animated={t["target"] for t in layout["tracks"] if t["property"] in {"lens","camera_shift_x","camera_shift_y"}}
    for a in layout.get("annotations",[]):
        build_annotation(a,scene,cameras,objects,font_set,a["camera"] in lens_animated)
    scene.frame_set(1)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(args.blend.resolve()))
    if args.render_to:
        scene.render.threads_mode = "FIXED"
        scene.render.threads = 4
        scene.render.filepath = str(args.render_to.resolve() / "frame-####")
        bpy.ops.render.render(animation=True)


if __name__=="__main__":
    main()
