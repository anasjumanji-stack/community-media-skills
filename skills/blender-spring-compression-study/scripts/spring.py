"""Original helical spring proxy with fixed base and authored length deformation."""
import math
import re
import bpy
from mathutils import Vector

def num(v,lo,hi):
    if type(v) not in (int,float) or not lo<=v<=hi or not math.isfinite(v):raise ValueError("Invalid finite number")
    return float(v)

def integer(v,lo,hi):
    if type(v) is not int or not lo<=v<=hi:raise ValueError("Invalid integer")
    return v

def ease(t):return t*t*(3-2*t)

def create_spring_study(collection,*,name="SpringStudy",rest_length=1.8,coil_radius=.28,
                        wire_radius=.035,turns=6,compressed_ratio=.60,stretched_ratio=1.15,
                        frame_start=1,frame_end=96):
    if not isinstance(collection,bpy.types.Collection) or collection.library is not None:raise ValueError("Explicit local collection required")
    if type(name) is not str or re.fullmatch(r"[A-Za-z0-9_-]{1,40}",name) is None:raise ValueError("Invalid name")
    length=num(rest_length,.3,6);radius=num(coil_radius,.08,1.5);wire=num(wire_radius,.008,.12)
    turns=integer(turns,2,12);compressed=num(compressed_ratio,.35,.90);stretched=num(stretched_ratio,1.02,1.6)
    first=integer(frame_start,1,100000);last=integer(frame_end,1,100000)
    if not 24<=last-first<=360 or wire>radius*.25 or length*compressed/turns<=2.5*wire:raise ValueError("Invalid span or narrow nominal pitch")
    mat_name=name+"_Surface"
    if bpy.data.objects.get(name) or bpy.data.meshes.get(name) or bpy.data.materials.get(mat_name):raise ValueError("Existing data conflict")
    steps=turns*24;sides=10;verts=[];faces=[];compressed_coords=[];stretched_coords=[]
    for i in range(steps+1):
        t=i/steps;theta=2*math.pi*turns*t
        center=Vector((radius*math.cos(theta),radius*math.sin(theta),length*t))
        radial=Vector((math.cos(theta),math.sin(theta),0))
        tangent=Vector((-radius*2*math.pi*turns*math.sin(theta),radius*2*math.pi*turns*math.cos(theta),length)).normalized()
        normal=tangent.cross(radial).normalized()
        for j in range(sides):
            phi=2*math.pi*j/sides
            p=center+wire*(math.cos(phi)*radial+math.sin(phi)*normal)
            verts.append(tuple(p));compressed_coords.append((p.x,p.y,p.z+length*(compressed-1)*t))
            stretched_coords.append((p.x,p.y,p.z+length*(stretched-1)*t))
            if i<steps:
                q=i*sides+j;qn=i*sides+(j+1)%sides
                faces.append((q,qn,qn+sides,q+sides))
    faces.append(tuple(reversed(range(sides))))
    faces.append(tuple(steps*sides+j for j in range(sides)))
    mesh=bpy.data.meshes.new(name);mesh.from_pydata(verts,[],faces);mesh.update()
    obj=bpy.data.objects.new(name,mesh);collection.objects.link(obj)
    mat=bpy.data.materials.new(mat_name);mat.diffuse_color=(.25,.42,.47,1);mat.use_nodes=True
    shader=mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value=(.25,.42,.47,1);shader.inputs["Metallic"].default_value=.42;shader.inputs["Roughness"].default_value=.48
    mesh.materials.append(mat)
    for p in mesh.polygons:p.use_smooth=True
    obj.shape_key_add(name="Basis");c=obj.shape_key_add(name="Compress");s=obj.shape_key_add(name="Stretch")
    for key,coords in ((c,compressed_coords),(s,stretched_coords)):
        for v,co in zip(key.data,coords):v.co=co
    times=[first,first+round((last-first)*.25),first+round((last-first)*.5),first+round((last-first)*.75),last]
    poses=[(0,0),(1,0),(0,0),(0,1),(0,0)]
    for k in range(4):
        for f in range(times[k],times[k+1]+1):
            u=ease((f-times[k])/(times[k+1]-times[k]))
            c.value=poses[k][0]*(1-u)+poses[k+1][0]*u;s.value=poses[k][1]*(1-u)+poses[k+1][1]*u
            c.keyframe_insert("value",frame=f,group="Spring length");s.keyframe_insert("value",frame=f,group="Spring length")
    action=mesh.shape_keys.animation_data.action;curves=getattr(action,"fcurves",None)
    if curves is None:
        curves=[]
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:curves.extend(bag.fcurves)
    for curve in curves:
        for p in curve.keyframe_points:p.interpolation="LINEAR"
    return {"spring":obj,"rest_length":length,"compressed_length":length*compressed,
            "stretched_length":length*stretched,"pose_frames":tuple(times),"ring_sides":sides}
