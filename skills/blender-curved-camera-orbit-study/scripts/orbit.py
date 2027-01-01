"""Original bounded smooth spherical camera orbit with explicit target metadata."""
import math
import re
import bpy
from mathutils import Vector

def number(v,lo,hi):
    if type(v) not in (int,float) or not lo<=v<=hi or not math.isfinite(v):raise ValueError("Invalid finite number")
    return float(v)

def integer(v,lo,hi):
    if type(v) is not int or not lo<=v<=hi:raise ValueError("Invalid integer")
    return v

def point(v):
    if type(v) not in (tuple,list) or len(v)!=3:raise ValueError("Expected explicit coordinate triple")
    return tuple(number(x,-1000,1000) for x in v)

def easing(t):
    t=max(0,min(1,t));return t*t*(3-2*t)

def intended_target(study,frame):
    t=easing((frame-study["frame_start"])/(study["frame_end"]-study["frame_start"]))
    return Vector(study["target_start"]).lerp(Vector(study["target_end"]),t)

def create_orbit_study(collection,*,name="OrbitStudy",radius=4.5,target_start=(0,0,1.2),
                       target_end=None,start_angle=-70,arc_degrees=65,elevation=15,
                       frame_start=1,frame_end=96,lens_mm=46):
    if not isinstance(collection,bpy.types.Collection) or collection.library is not None:raise ValueError("Explicit local collection required")
    if type(name) is not str or re.fullmatch(r"[A-Za-z0-9_-]{1,40}",name) is None:raise ValueError("Invalid name")
    radius=number(radius,.2,100);a=point(target_start);b=a if target_end is None else point(target_end)
    start=number(start_angle,-360,360);arc=number(arc_degrees,-360,360);elev=math.radians(number(elevation,-75,75))
    first=integer(frame_start,1,100000);last=integer(frame_end,1,100000);lens=number(lens_mm,20,100)
    span=last-first
    if not 12<=span<=360 or abs(arc)<5 or abs(arc)/span>8:raise ValueError("Invalid or undersampled orbit span")
    if bpy.data.objects.get(name) or bpy.data.cameras.get(name):raise ValueError("Existing camera name conflict")
    data=bpy.data.cameras.new(name);data.lens=lens;data.clip_start=.01;data.clip_end=2000
    cam=bpy.data.objects.new(name,data);collection.objects.link(cam);cam.rotation_mode="QUATERNION"
    study={"camera":cam,"radius":radius,"target_start":a,"target_end":b,"frame_start":first,"frame_end":last}
    prev=None
    for f in range(first,last+1):
        u=easing((f-first)/span);target=intended_target(study,f)
        angle=math.radians(start+arc*u)
        off=Vector((radius*math.cos(elev)*math.cos(angle),radius*math.cos(elev)*math.sin(angle),radius*math.sin(elev)))
        cam.location=target+off
        rot=(-off).to_track_quat("-Z","Y")
        if prev is not None and prev.dot(rot)<0:rot.negate()
        cam.rotation_quaternion=rot;prev=rot.copy()
        cam.keyframe_insert("location",frame=f,group="Curved orbit")
        cam.keyframe_insert("rotation_quaternion",frame=f,group="Target aim")
    action=cam.animation_data.action;curves=getattr(action,"fcurves",None)
    if curves is None:
        curves=[]
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:curves.extend(bag.fcurves)
    for curve in curves:
        for p in curve.keyframe_points:p.interpolation="LINEAR"
    return study
