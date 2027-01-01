"""Original anchored cartoon head and two-eye target reaction blocking study."""
import math,re
import bpy
from mathutils import Vector,Euler

def num(v,lo,hi):
    if type(v) not in (int,float) or not lo<=v<=hi or not math.isfinite(v):raise ValueError("Invalid finite number")
    return float(v)
def integer(v,lo,hi):
    if type(v) is not int or not lo<=v<=hi:raise ValueError("Invalid integer")
    return v
def ease(t):return t*t*(3-2*t)
def point(v,s):
    if type(v) not in (list,tuple) or len(v)!=3:raise ValueError("Expected explicit point triple")
    return Vector((num(v[0],-1.4,1.4)*s,num(v[1],-3.5,-.8)*s,num(v[2],.75,2.2)*s))
def angles(v):
    return -math.atan2(v.z,math.hypot(v.x,v.y)),math.atan2(v.x,-v.y)
def clamp(value,bound):
    return max(-bound,min(bound,value))
def mat(name,color):
    m=bpy.data.materials.new(name);m.diffuse_color=(*color,1);m.use_nodes=True
    p=m.node_tree.nodes.get("Principled BSDF");p.inputs["Base Color"].default_value=(*color,1);p.inputs["Roughness"].default_value=.70
    return m
def empty(c,name,parent=None,loc=(0,0,0)):
    o=bpy.data.objects.new(name,None);c.objects.link(o);o.parent=parent;o.location=loc;return o
def ellipsoid(c,name,parent,center,radii,material):
    a,b,d=radii;cx,cy,cz=center;segments=24;rings=12;v=[(cx,cy,cz-d)];f=[]
    for j in range(1,rings):
        phi=-math.pi/2+math.pi*j/rings
        for i in range(segments):
            t=2*math.pi*i/segments;v.append((cx+a*math.cos(phi)*math.cos(t),cy+b*math.cos(phi)*math.sin(t),cz+d*math.sin(phi)))
    top=len(v);v.append((cx,cy,cz+d))
    for i in range(segments):
        ni=(i+1)%segments;f.append((0,1+ni,1+i))
        for j in range(rings-2):
            q=1+j*segments+i;p=1+j*segments+ni;f.append((q,p,p+segments,q+segments))
        k=1+(rings-2)*segments;f.append((k+i,k+ni,top))
    mesh=bpy.data.meshes.new(name);mesh.from_pydata(v,[],f);mesh.update()
    o=bpy.data.objects.new(name,mesh);c.objects.link(o);o.parent=parent;mesh.materials.append(material)
    for p in mesh.polygons:p.use_smooth=True
    return o
def linear(o):
    action=o.animation_data.action;curves=getattr(action,"fcurves",None)
    if curves is None:
        curves=[]
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:curves.extend(bag.fcurves)
    for curve in curves:
        for p in curve.keyframe_points:p.interpolation="LINEAR"
def create_look_study(collection,*,name="LookStudy",scale=1.0,
                      target_a=(-.85,-2.2,1.35),target_b=(.9,-2.0,1.65),frame_start=1,frame_end=96):
    if not isinstance(collection,bpy.types.Collection) or collection.library is not None:raise ValueError("Explicit local collection required")
    if type(name) is not str or re.fullmatch(r"[A-Za-z0-9_-]{1,40}",name) is None:raise ValueError("Invalid name")
    s=num(scale,.4,2);a=point(target_a,s);b=point(target_b,s)
    first=integer(frame_start,1,100000);last=integer(frame_end,1,100000)
    if not 48<=last-first<=240:raise ValueError("Invalid frame span")
    pivot_pos=Vector((0,0,1.10*s));da=a-pivot_pos;db=b-pivot_pos
    if da.angle(db)<math.radians(12):raise ValueError("Targets must be distinct directions")
    aa=angles(da);ab=angles(db)
    for pitch,yaw in (aa,ab):
        if abs(pitch)>math.radians(30) or abs(yaw)>math.radians(55):raise ValueError("Target outside authored head angle range")
    names=["Root","Torso","Neck","HeadPivot","Head","EyePivotL","EyePivotR","EyeL","EyeR","PupilL","PupilR","TargetA","TargetB"]
    ids={k:f"{name}_{k}" for k in names};mids=[name+"_BodyMat",name+"_SkinMat",name+"_EyeMat",name+"_PupilMat",name+"_TargetAMat",name+"_TargetBMat"]
    if any(bpy.data.objects.get(x) or bpy.data.meshes.get(x) for x in ids.values()) or any(bpy.data.materials.get(x) for x in mids):raise ValueError("Existing data conflict")
    body=mat(mids[0],(.13,.32,.40));skin=mat(mids[1],(.54,.32,.18));white=mat(mids[2],(.84,.84,.74))
    ink=mat(mids[3],(.055,.071,.045));ma=mat(mids[4],(.61,.28,.12));mb=mat(mids[5],(.15,.54,.32))
    root=empty(collection,ids["Root"])
    torso=ellipsoid(collection,ids["Torso"],root,(0,0,.58*s),(.25*s,.16*s,.48*s),body)
    ellipsoid(collection,ids["Neck"],root,(0,0,1.03*s),(.09*s,.09*s,.13*s),skin)
    head=empty(collection,ids["HeadPivot"],root,pivot_pos)
    ellipsoid(collection,ids["Head"],head,(0,0,.18*s),(.23*s,.17*s,.25*s),skin)
    eyes=[]
    for side,sgn in (("L",-1),("R",1)):
        eye=empty(collection,ids["EyePivot"+side],head,(sgn*.095*s,-.141*s,.215*s))
        ellipsoid(collection,ids["Eye"+side],eye,(0,0,0),(.073*s,.064*s,.080*s),white)
        ellipsoid(collection,ids["Pupil"+side],eye,(0,-.060*s,0),(.035*s,.018*s,.043*s),ink)
        eyes.append(eye)
    markers=[ellipsoid(collection,ids[k],root,p,(.085*s,.085*s,.085*s),m) for k,p,m in (("TargetA",a,ma),("TargetB",b,mb))]
    span=last-first;beats=[first,first+round(.20*span),first+round(.36*span),first+round(.55*span),first+round(.73*span),last]
    neutral=Vector((0,-2.3*s,1.10*s))
    targets=[neutral,a,a,b,b,neutral];headposes=[(0,0),aa,aa,ab,ab,(0,0)]
    for i in range(5):
        for f in range(beats[i],beats[i+1]+1):
            u=(f-beats[i])/(beats[i+1]-beats[i]);h=ease(u);e=ease(min(1,u*1.45))
            pitch,yaw=[x+(y-x)*h for x,y in zip(headposes[i],headposes[i+1])]
            head.rotation_euler=(pitch,0,yaw);head.keyframe_insert("rotation_euler",frame=f,group="Head gaze")
            q=Euler((pitch,0,yaw),"XYZ").to_quaternion()
            focus=targets[i].lerp(targets[i+1],e)
            for eye in eyes:
                origin=pivot_pos+q @ eye.location
                local=q.inverted()@(focus-origin)
                ep,ey=angles(local)
                eye.rotation_euler=(clamp(ep,math.radians(18)),0,clamp(ey,math.radians(23)))
                eye.keyframe_insert("rotation_euler",frame=f,group="Eye gaze")
    for o in [head,*eyes]:linear(o)
    return {"root":root,"torso":torso,"head":head,"eyes":tuple(eyes),"markers":tuple(markers),
            "target_a":tuple(a),"target_b":tuple(b),"beats":tuple(beats)}
