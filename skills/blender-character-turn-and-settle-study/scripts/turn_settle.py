"""Original anchored toy torso/head reaction turn with authored limb lag."""
import math,re
import bpy

def num(v,lo,hi):
    if type(v) not in (int,float) or not lo<=v<=hi or not math.isfinite(v):raise ValueError("Invalid finite number")
    return float(v)
def integer(v,lo,hi):
    if type(v) is not int or not lo<=v<=hi:raise ValueError("Invalid integer")
    return v
def ease(t):return t*t*(3-2*t)
def mat(name,color):
    m=bpy.data.materials.new(name);m.diffuse_color=(*color,1);m.use_nodes=True
    p=m.node_tree.nodes.get("Principled BSDF");p.inputs["Base Color"].default_value=(*color,1);p.inputs["Roughness"].default_value=.74
    return m
def empty(c,name,parent=None,loc=(0,0,0)):
    o=bpy.data.objects.new(name,None);c.objects.link(o);o.parent=parent;o.location=loc;return o
def ellipsoid(c,name,parent,center,radii,material):
    a,b,d=radii;cx,cy,cz=center;segments=20;rings=10;v=[(cx,cy,cz-d)];f=[]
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
    data=bpy.data.meshes.new(name);data.from_pydata(v,[],f);data.update()
    obj=bpy.data.objects.new(name,data);c.objects.link(obj);obj.parent=parent;data.materials.append(material)
    for p in data.polygons:p.use_smooth=True
    return obj
def linear(o):
    action=o.animation_data.action;curves=getattr(action,"fcurves",None)
    if curves is None:
        curves=[]
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:curves.extend(bag.fcurves)
    for curve in curves:
        for p in curve.keyframe_points:p.interpolation="LINEAR"
def create_turn_study(collection,*,name="TurnStudy",scale=1.0,turn_degrees=40,frame_start=1,frame_end=81):
    if not isinstance(collection,bpy.types.Collection) or collection.library is not None:raise ValueError("Explicit local collection required")
    if type(name) is not str or re.fullmatch(r"[A-Za-z0-9_-]{1,40}",name) is None:raise ValueError("Invalid name")
    s=num(scale,.4,2);turn=math.radians(num(turn_degrees,-60,60));first=integer(frame_start,1,100000);last=integer(frame_end,1,100000)
    if abs(turn)<math.radians(15) or not 36<=last-first<=240:raise ValueError("Invalid turn magnitude or frame span")
    keys=("Root","Pelvis","TorsoPivot","Body","HeadPivot","Head","FaceMark","LegL","LegR","FootL","FootR",
          "ArmPivotL","ArmPivotR","ArmL","ArmR","HandL","HandR")
    ids={k:f"{name}_{k}" for k in keys};mids=[name+"_BodyMat",name+"_LegMat",name+"_SkinMat",name+"_MarkMat"]
    if any(bpy.data.objects.get(x) or bpy.data.meshes.get(x) for x in ids.values()) or any(bpy.data.materials.get(x) for x in mids):raise ValueError("Existing data conflict")
    body=mat(mids[0],(.17,.35,.43));leg=mat(mids[1],(.24,.26,.28));skin=mat(mids[2],(.55,.32,.18));mark=mat(mids[3],(.09,.13,.13))
    root=empty(collection,ids["Root"])
    pelvis=empty(collection,ids["Pelvis"],root,(0,0,.65*s))
    torso=empty(collection,ids["TorsoPivot"],pelvis)
    ellipsoid(collection,ids["Body"],torso,(0,0,.24*s),(.21*s,.15*s,.30*s),body)
    head=empty(collection,ids["HeadPivot"],torso,(0,0,.52*s))
    ellipsoid(collection,ids["Head"],head,(0,0,.16*s),(.18*s,.15*s,.20*s),skin)
    ellipsoid(collection,ids["FaceMark"],head,(0,-.144*s,.17*s),(.063*s,.017*s,.035*s),mark)
    arms=[];hands=[];feet=[]
    for side,sign in (("L",-1),("R",1)):
        ellipsoid(collection,ids["Leg"+side],root,(sign*.112*s,0,.33*s),(.085*s,.088*s,.30*s),leg)
        feet.append(ellipsoid(collection,ids["Foot"+side],root,(sign*.112*s,-.036*s,.055*s),(.088*s,.12*s,.055*s),leg))
        arm=empty(collection,ids["ArmPivot"+side],torso,(sign*.21*s,0,.40*s))
        ellipsoid(collection,ids["Arm"+side],arm,(0,0,-.16*s),(.065*s,.065*s,.18*s),body)
        hands.append(ellipsoid(collection,ids["Hand"+side],arm,(0,0,-.35*s),(.057*s,.057*s,.065*s),skin))
        arms.append(arm)
    span=last-first;beats=[first,first+round(.19*span),first+round(.43*span),first+round(.64*span),first+round(.82*span),last]
    # (torso yaw fraction, world head yaw fraction, local arm lag fraction)
    poses=[(0,0,0),(-.08,.35,-.10),(.57,.88,-.42),(1.05,1.02,.25),(.99,1.0,-.07),(1,1,0)]
    for i in range(5):
        for f in range(beats[i],beats[i+1]+1):
            u=ease((f-beats[i])/(beats[i+1]-beats[i]))
            ty,hy,lag=[a+(b-a)*u for a,b in zip(poses[i],poses[i+1])]
            torso.rotation_euler=(0,0,turn*ty);head.rotation_euler=(0,0,turn*(hy-ty))
            torso.keyframe_insert("rotation_euler",frame=f,group="Torso turn")
            head.keyframe_insert("rotation_euler",frame=f,group="Head lead")
            for j,arm in enumerate(arms):
                sign=-1 if j==0 else 1
                arm.rotation_euler=(turn*lag*sign,sign*math.radians(-10),turn*lag*.25)
                arm.keyframe_insert("rotation_euler",frame=f,group="Independent arm lag")
    for o in (torso,head,*arms):linear(o)
    return {"root":root,"pelvis":pelvis,"torso":torso,"head":head,"arms":tuple(arms),"hands":tuple(hands),"feet":tuple(feet),"beats":tuple(beats),"target_yaw":turn}
