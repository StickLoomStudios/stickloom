"""Editable Blender mesh, casting and curve primitives."""
import bpy
from mathutils import Vector

def link(name, mesh, material):
    item = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(item)
    if material and not mesh.materials:
        mesh.materials.append(material)
    return item


def mesh(name, vertices, faces, material=None, smooth=False):
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices, [], faces)
    data.update()
    for face in data.polygons:
        face.use_smooth = smooth
    return link(name, data, material)


def bevel(item, width, segments=3):
    mod = item.modifiers.new("Machined edge radius", "BEVEL")
    mod.width = width
    mod.segments = segments
    mod = item.modifiers.new("Weighted corner normals", "WEIGHTED_NORMAL")
    mod.keep_sharp = True
    return item


def box(name, loc, size, material, edge=.045):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(material)
    if edge:
        bevel(obj, edge)
    return obj


def cylinder(name, start, end, radius, material, vertices=48, edge=.008):
    start, end = Vector(start), Vector(end)
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=(end-start).length,
                                      location=(start+end)/2)
    obj = bpy.context.object
    obj.name = name
    obj.rotation_euler = (end-start).to_track_quat("Z", "Y").to_euler()
    obj.data.materials.append(material)
    if vertices > 6:
        for face in obj.data.polygons:
            face.use_smooth = len(face.vertices) == 4
    if edge:
        bevel(obj, edge, 2)
    return obj


def tube(name, points, radius, material, closed=False, resolution=3):
    data = bpy.data.curves.new(name, "CURVE")
    data.dimensions = "3D"
    data.resolution_u = 1
    data.bevel_depth = radius
    data.bevel_resolution = resolution
    data.use_fill_caps = True
    spline = data.splines.new("POLY")
    spline.points.add(len(points)-1)
    for point, xyz in zip(spline.points, points):
        point.co = (*xyz, 1)
    spline.use_cyclic_u = closed
    return link(name, data, material)
