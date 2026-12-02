"""Local easing, track authoring and axial explode travel."""
import bpy

def empty(name):
    handle=bpy.data.objects.new(name,None)
    bpy.context.collection.objects.link(handle)
    return handle


def key(item, property, values, index=-1):
    for frame,value in values:
        if index >= 0:
            getattr(item,property)[index]=value
        else:
            setattr(item,property,value)
        item.keyframe_insert(data_path=property,frame=frame,index=index)


def profile_action(item, *, interpolation="BEZIER"):
    if not item.animation_data or not item.animation_data.action:
        return
    for curve in item.animation_data.action.fcurves:
        for point in curve.keyframe_points:
            point.interpolation=interpolation
            point.handle_left_type='AUTO_CLAMPED'
            point.handle_right_type='AUTO_CLAMPED'


def travel(item,distance,pose,start=31,finish=122):
    if pose=='motion':
        key(item,"location",[(1,0),(start,0),(finish,distance),(196,distance)],1)
        profile_action(item)
    elif pose=='open':
        item.location.y=distance
