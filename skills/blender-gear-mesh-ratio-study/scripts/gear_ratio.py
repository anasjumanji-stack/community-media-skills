"""Original stylized two-gear visual ratio study; not physical contact simulation."""
import math
import re
import bpy

def num(v,lo,hi):
    if type(v) not in (int,float) or not lo<=v<=hi or not math.isfinite(v):raise ValueError("Invalid finite number")
    return float(v)
def integer(v,lo,hi):
    if type(v) is not int or not lo<=v<=hi:raise ValueError("Invalid integer")
    return v
def material(name,color):
    mat=bpy.data.materials.new(name);mat.diffuse_color=(*color,1);mat.use_nodes=True
    p=mat.node_tree.nodes.get("Principled BSDF");p.inputs["Base Color"].default_value=(*color,1)
    p.inputs["Metallic"].default_value=.28;p.inputs["Roughness"].default_value=.53
    return mat
def linear(obj):
    action=obj.animation_data.action;curves=getattr(action,"fcurves",None)
    if curves is None:
        curves=[]
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:curves.extend(bag.fcurves)
    for curve in curves:
        for p in curve.keyframe_points:p.interpolation="LINEAR"
def gear(collection,name,n,scale,thickness,position,materials):
    pitch=scale*n/2;root=pitch-.58*scale;tip=pitch+.46*scale
    outline=[]
    for i in range(n):
        center=2*math.pi*i/n
        for phase,r in [(-.5,root),(-.23,tip),(.23,tip),(.5-1e-3,root)]:
            theta=center+phase*2*math.pi/n
            outline.append((r*math.cos(theta),r*math.sin(theta)))
    m=len(outline);verts=[(x,y,-thickness/2) for x,y in outline]+[(x,y,thickness/2) for x,y in outline]
    bottom=len(verts);verts.append((0,0,-thickness/2));top=len(verts);verts.append((0,0,thickness/2))
    faces=[];ids=[]
    for i in range(m):
        j=(i+1)%m;face_material=1 if i//4==0 else 0
        faces.extend([(bottom,j,i),(top,m+i,m+j),(i,j,m+j,m+i)])
        ids.extend([face_material,face_material,face_material])
    data=bpy.data.meshes.new(name);data.from_pydata(verts,[],faces);data.update()
    obj=bpy.data.objects.new(name,data);collection.objects.link(obj);obj.location=position
    for mat in materials:data.materials.append(mat)
    for p,slot in zip(data.polygons,ids):p.material_index=slot
    return obj

def create_gear_study(collection,*,name="GearStudy",teeth_driver=16,teeth_driven=24,
                      tooth_scale=.12,thickness=.18,turns=1.25,frame_start=1,frame_end=96):
    if not isinstance(collection,bpy.types.Collection) or collection.library is not None:raise ValueError("Explicit local collection required")
    if type(name) is not str or re.fullmatch(r"[A-Za-z0-9_-]{1,40}",name) is None:raise ValueError("Invalid name")
    first_n=integer(teeth_driver,8,48);second_n=integer(teeth_driven,8,48)
    scale=num(tooth_scale,.03,.30);width=num(thickness,.04,.45);turns=num(turns,-4,4)
    first=integer(frame_start,1,100000);last=integer(frame_end,1,100000)
    if not 12<=last-first<=360 or abs(turns)<.125 or abs(turns)*first_n/(last-first)>.45:
        raise ValueError("Invalid or undersampled motion")
    ids=[name+"_Driver",name+"_Driven"];mids=[name+"_DriverMat",name+"_DrivenMat",name+"_Marker"]
    if any(bpy.data.objects.get(x) or bpy.data.meshes.get(x) for x in ids) or any(bpy.data.materials.get(x) for x in mids):raise ValueError("Existing data conflict")
    a=material(mids[0],(.12,.31,.39));b=material(mids[1],(.48,.32,.17));c=material(mids[2],(.75,.72,.46))
    pitch1=scale*first_n/2;pitch2=scale*second_n/2;distance=pitch1+pitch2
    driver=gear(collection,ids[0],first_n,scale,width,(0,0,0),[a,c])
    driven=gear(collection,ids[1],second_n,scale,width,(distance,0,0),[b,c])
    # Gap-facing start is nominal visual positioning, not conjugate/involute mesh.
    phase=math.pi-math.pi/second_n
    ratio=-first_n/second_n
    total=turns*2*math.pi
    for obj,start,travel in ((driver,0,total),(driven,phase,total*ratio)):
        obj.rotation_mode="XYZ";obj.rotation_euler=(0,0,start)
        obj.keyframe_insert("rotation_euler",frame=first,group="Gear ratio")
        obj.rotation_euler=(0,0,start+travel)
        obj.keyframe_insert("rotation_euler",frame=last,group="Gear ratio")
        linear(obj)
    return {"driver":driver,"driven":driven,"teeth":(first_n,second_n),"pitch_radii":(pitch1,pitch2),
            "center_distance":distance,"ratio":ratio,"driver_travel":total,"driven_phase":phase,
            "frame_start":first,"frame_end":last}
