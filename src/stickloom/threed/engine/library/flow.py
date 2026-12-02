"""Procedural finite-width liquid films for the EEVEE close-up and cutaway."""
from math import pi, sin
import bpy

from .primitives import mesh
from .materials import rgb


def signal(name, color, strength=1):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    tree = material.node_tree
    tree.nodes.clear()
    out = tree.nodes.new("ShaderNodeOutputMaterial")
    emission = tree.nodes.new("ShaderNodeEmission")
    emission.inputs["Color"].default_value = (*rgb(color), 1)
    emission.inputs["Strength"].default_value = strength
    tree.links.new(emission.outputs[0], out.inputs[0])
    return material, emission.inputs["Strength"]


def animated_phase(channel, values):
    for frame,value in values:
        channel.default_value=value
        channel.keyframe_insert(data_path="default_value",frame=frame)


def op(tree, mode, a, b):
    node = tree.nodes.new("ShaderNodeMath")
    node.operation = mode
    for slot,val in zip(node.inputs,(a,b)):
        if isinstance(val,(int,float)):
            slot.default_value = val
        else:
            tree.links.new(val,slot)
    return node.outputs[0]


def liquid_shader(name, warm=True, *, duct=False):
    """Semi-transparent wet sheet. Animated UV features carry flow direction."""
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    mat.surface_render_method='BLENDED' if duct else 'DITHERED'
    mat.use_transparent_shadow=False
    tree=mat.node_tree
    nodes,link=tree.nodes,tree.links.new
    p=nodes.get("Principled BSDF")
    p.inputs["Metallic"].default_value=0
    p.inputs["IOR"].default_value=1.333
    p.inputs["Specular IOR Level"].default_value=.24
    p.inputs["Coat Weight"].default_value=.12
    p.inputs["Coat Roughness"].default_value=.16
    p.inputs["Emission Strength"].default_value=.13 if duct else .09
    p.inputs["Emission Color"].default_value=(*rgb("c54c12" if warm else "0a50ac"),1)
    uv=nodes.new("ShaderNodeTexCoord")
    split=nodes.new("ShaderNodeSeparateXYZ")
    link(uv.outputs["UV"],split.inputs[0])
    u,v=split.outputs["X"], split.outputs["Y"]
    phase=nodes.new("ShaderNodeValue")
    phase.label="Signed axial advection"
    output_phase=phase.outputs[0]
    coords=nodes.new("ShaderNodeCombineXYZ")
    link(op(tree,"MULTIPLY",u,2.4),coords.inputs["X"])
    link(op(tree,"ADD",op(tree,"MULTIPLY",v,12.3),output_phase),coords.inputs["Y"])
    link(op(tree,"MULTIPLY",u,.4),coords.inputs["Z"])
    noise=nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value=1.37
    noise.inputs["Detail"].default_value=2.0
    noise.inputs["Roughness"].default_value=.54
    link(coords.outputs[0],noise.inputs["Vector"])
    fac=noise.outputs["Fac"]
    if not duct:
        link(op(tree,"ADD",.067,op(tree,"MULTIPLY",fac,.172)),p.inputs["Emission Strength"])
    tint=nodes.new("ShaderNodeValToRGB")
    pair=("e46324","a44923") if warm else ("278abf","174c9c")
    # Both liquids vary gently along the same axis. Flow runs in opposite directions.
    for stop,pos,hex_color in zip(tint.color_ramp.elements, (.11,.89),pair):
        stop.position=pos
        stop.color=(*rgb(hex_color),1)
    link(v,tint.inputs[0])
    link(tint.outputs["Color"],p.inputs["Base Color"])
    alpha=op(tree,"MULTIPLY",op(tree,"SUBTRACT",1,op(tree,"MULTIPLY",op(tree,"ABSOLUTE",op(tree,"SUBTRACT",u,.5),0),1.66)),.82 if duct else .75)
    alpha=op(tree,"ADD",alpha,op(tree,"MULTIPLY",fac,.19))
    link(alpha,p.inputs["Alpha"])
    link(op(tree,"ADD",.14,op(tree,"MULTIPLY",fac,.13)),p.inputs["Roughness"])
    bump=nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value=.19
    bump.inputs["Distance"].default_value=.0032 if duct else .0047
    link(fac,bump.inputs["Height"])
    link(bump.outputs["Normal"],p.inputs["Normal"])
    return mat,output_phase


def film(name, center, y, material, hand, *, width, start=-1.30, end=1.31, follow=.30, relief=None):
    vertices,uvs,faces=[],[],[]
    sides=14
    steps=106
    for j in range(steps+1):
        v=j/steps
        z=start+(end-start)*v
        spine=center+.035*sin(z*2.7+center*5)+.018*sin(z*7.2-center*4)
        taper=.54+.46*(max(0.,sin(pi*v))**.35)
        for i in range(sides+1):
            u=i/sides
            lateral=2*u-1
            local=spine+width*taper*lateral*(1+.09*sin(11*z+center*6+u))
            depth=.008*(1-lateral*lateral)+.0028*sin(22*z+local*15)
            height=y+depth+(follow*relief(local,z,hand) if relief else 0)
            vertices.append((local,height,z))
            uvs.append((u,v))
            if j and i:
                b=j*(sides+1)+i
                faces.append((b-sides-2,b-sides-1,b,b-1))
    obj=mesh(name,vertices,faces,material,True)
    uv_layer=obj.data.uv_layers.new(name="Flow UV")
    for loop in obj.data.loops:
        uv_layer.data[loop.index].uv=uvs[loop.vertex_index]
    return obj


def chevron(name,x,y,z,direction,size,material):
    verts=[(x+dx*size,y,z+direction*dz*size)
           for dx,dz in ((0,.83),(-.51,-.35),(0,-.08),(.51,-.35))]
    return mesh(name,verts,[(0,1,2),(0,2,3)],material,True)
