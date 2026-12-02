"""Procedural finish library. All colors below are authored in sRGB."""
import bpy


def rgb(hex_color):
    raw = [int(hex_color[i:i+2],16)/255 for i in (0,2,4)]
    return tuple(v/12.92 if v < .04045 else ((v+.055)/1.055)**2.4 for v in raw)


def surface(name, hex_color, roughness=.4, metallic=0., coat=0., emissive=None, strength=0.):
    material = bpy.data.materials.new(name)
    material.diffuse_color = (*rgb(hex_color),1)
    material.use_nodes = True
    p = material.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value = (*rgb(hex_color),1)
    p.inputs["Roughness"].default_value = roughness
    p.inputs["Metallic"].default_value = metallic
    p.inputs["Coat Weight"].default_value = coat
    p.inputs["Coat Roughness"].default_value = .27
    if emissive:
        p.inputs["Emission Color"].default_value = (*rgb(emissive),1)
        p.inputs["Emission Strength"].default_value = strength
    return material


def noise_finish(material, low, high, scale, stretch, rough=(.27,.43), bump=.018):
    tree = material.node_tree
    nodes, links = tree.nodes, tree.links
    p=nodes.get("Principled BSDF")
    coords=nodes.new("ShaderNodeTexCoord")
    coords.location=(-810,100)
    vector=nodes.new("ShaderNodeVectorMath")
    vector.operation="MULTIPLY"
    vector.inputs[1].default_value=stretch
    vector.location=(-645,100)
    noise=nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value=scale
    noise.inputs["Detail"].default_value=2
    noise.inputs["Roughness"].default_value=.58
    noise.location=(-465,100)
    link=links.new
    link(coords.outputs["Object"],vector.inputs[0])
    link(vector.outputs["Vector"],noise.inputs["Vector"])
    color=nodes.new("ShaderNodeValToRGB")
    color.label="Surface variation"
    color.location=(-230,290)
    for stop,position,value in zip(color.color_ramp.elements,(.19,.84),(low,high)):
        stop.position=position
        stop.color=(*rgb(value),1)
    link(noise.outputs["Fac"],color.inputs["Fac"])
    link(color.outputs["Color"],p.inputs["Base Color"])
    remap=nodes.new("ShaderNodeMapRange")
    remap.location=(-220,0)
    remap.inputs["To Min"].default_value, remap.inputs["To Max"].default_value=rough
    link(noise.outputs["Fac"],remap.inputs["Value"])
    link(remap.outputs["Result"],p.inputs["Roughness"])
    n=nodes.new("ShaderNodeBump")
    n.location=(-15,-110)
    n.inputs["Strength"].default_value=.27
    n.inputs["Distance"].default_value=bump
    link(noise.outputs["Fac"],n.inputs["Height"])
    link(n.outputs["Normal"],p.inputs["Normal"])
    p.location=(210,120)
    nodes.get("Material Output").location=(540,120)
    return material


def palette():
    return {
        "steel": noise_finish(surface("316 style • brushed stainless", "a6b1b9", .35, .74),
                              "8d9da6","b9c2c7",94,(.25,1.5,4.2),(.31,.37),.00068),
        "chrome": noise_finish(surface("Turned bright steel", "c5cbd0", .25, .83),
                               "87949e","c4cbd0",54,(1,3.8,1),(.24,.31),.00064),
        "ink": surface("Ink anodized metal", "182938", .39, .46, .18),
        "cobalt": noise_finish(surface("Cobalt powder coat", "224287", .31, .32, .38),
                               "183169","284988",95,(1,1,1),(.31,.38),.0018),
        "rubber": noise_finish(surface("Graphite elastomer", "34383c", .65, .03),
                               "252c34","4a5052",75,(1,1,1),(.53,.67),.002),
        "orange": surface("Baked vermilion enamel", "d24c24", .28, .34, .52),
        "dark": surface("Bore interior", "101820", .52, .11),
        "inlay": surface("Dark frame inlay", "273446", .34, .48),
        "etch": surface("Etched ivory mark", "e5e5d9", .39, .16),
    }
