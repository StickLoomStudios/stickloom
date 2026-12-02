"""Shared lenses, color pipeline and compact light rigs for the refinement."""
from math import pi
import bpy
from mathutils import Vector
from .primitives import box
from .materials import rgb, surface


def aim(obj, point):
    obj.rotation_euler = (Vector(point)-obj.location).to_track_quat("-Z","Y").to_euler()


def world(scene,tint,energy):
    scene.world=bpy.data.worlds.new("Studio environment")
    scene.world.use_nodes=True
    background=scene.world.node_tree.nodes.get("Background")
    background.inputs["Color"].default_value=(*rgb(tint),1)
    background.inputs["Strength"].default_value=energy


def area(name,loc,target,power,size,short=None,tint="ffffff",shadows=True):
    spec=bpy.data.lights.new(name,"AREA")
    spec.energy=power
    spec.color=rgb(tint)
    spec.shape="RECTANGLE" if short else "DISK"
    spec.size=size
    spec.use_shadow=shadows
    if short:
        spec.size_y=short
    obj=bpy.data.objects.new(name,spec)
    bpy.context.collection.objects.link(obj)
    obj.location=loc
    aim(obj,target)
    return obj


def camera(scene,location,target,*,lens=50,scale=None,shift=0):
    spec=bpy.data.cameras.new("Editorial lens")
    spec.lens=lens
    spec.shift_x=shift
    spec.clip_start=.009
    spec.clip_end=140
    obj=bpy.data.objects.new("Cinema camera",spec)
    bpy.context.collection.objects.link(obj)
    obj.location=location
    aim(obj,target)
    if scale:
        spec.type="ORTHO"
        spec.ortho_scale=scale
    scene.camera=obj
    return obj


def text(name,body,loc,size,material):
    data=bpy.data.curves.new(name,"FONT")
    data.body=body
    data.size=size
    obj=bpy.data.objects.new(name,data)
    bpy.context.collection.objects.link(obj)
    obj.location=loc
    obj.rotation_euler=(pi/2,0,0)
    data.materials.append(material)
    return obj


def stage(name,colors,z=-1.94,breaks=(-4,4)):
    mat=surface(name,colors[0],.64)
    tree=mat.node_tree
    nodes,link=tree.nodes,tree.links.new
    geo=nodes.new("ShaderNodeNewGeometry")
    dot=nodes.new("ShaderNodeVectorMath")
    dot.operation='DOT_PRODUCT'
    dot.inputs[1].default_value=(.33,1,0)
    link(geo.outputs["Position"],dot.inputs[0])
    map_range=nodes.new("ShaderNodeMapRange")
    map_range.clamp=True
    map_range.inputs["From Min"].default_value=breaks[0]
    map_range.inputs["From Max"].default_value=breaks[1]
    link(dot.outputs["Value"],map_range.inputs[0])
    ramp=nodes.new("ShaderNodeValToRGB")
    for stop,color in zip(ramp.color_ramp.elements,colors):
        stop.color=(*rgb(color),1)
    ramp.color_ramp.interpolation='EASE'
    link(map_range.outputs[0],ramp.inputs[0])
    finish=nodes.get("Principled BSDF")
    link(ramp.outputs[0],finish.inputs["Base Color"])
    link(ramp.outputs[0],finish.inputs["Emission Color"])
    finish.inputs["Emission Strength"].default_value=.16
    return box(name,(0,0,z-.18),(200,200,.36),mat,0)
