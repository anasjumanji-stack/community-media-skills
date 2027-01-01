"""Original articulated planar toy reaction, anticipation and target-pointing study."""
import math,re
import bpy
from mathutils import Vector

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
    mesh=bpy.data.meshes.new(name);mesh.from_pydata(v,[],f);mesh.update()
    obj=bpy.data.objects.new(name,mesh);c.objects.link(obj);obj.parent=parent;mesh.materials.append(material)
    for p in mesh.polygons:p.use_smooth=True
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
def create_reaction_study(collection,*,name="ReactionStudy",scale=1.0,target=(2.3,1.4),frame_start=1,frame_end=96):
    if not isinstance(collection,bpy.types.Collection) or collection.library is not None:raise ValueError("Explicit local collection required")
    if type(name) is not str or re.fullmatch(r"[A-Za-z0-9_-]{1,40}",name) is None:raise ValueError("Invalid name")
    s=num(scale,.4,2)
    if type(target) not in (tuple,list) or len(target)!=2:raise ValueError("Expected explicit target pair")
    tx=num(target[0],1.3,3.6)*s;tz=num(target[1],.65,2.4)*s
    first=integer(frame_start,1,100000);last=integer(frame_end,1,100000)
    if not 36<=last-first<=240:raise ValueError("Invalid frame span")
    keys=("Root","Torso","Head","Body","LegL","LegR","FootL","FootR","Shoulder","UpperArm","Elbow","Forearm","Hand","Finger","FreeArm","Target")
    ids={k:f"{name}_{k}" for k in keys};mids=[name+"_BodyMat",name+"_LegMat",name+"_SkinMat",name+"_TargetMat"]
    if any(bpy.data.objects.get(x) or bpy.data.meshes.get(x) for x in ids.values()) or any(bpy.data.materials.get(x) for x in mids):raise ValueError("Existing data conflict")
    body=mat(mids[0],(.13,.35,.42));leg=mat(mids[1],(.24,.25,.25));skin=mat(mids[2],(.55,.33,.18));target_mat=mat(mids[3],(.65,.37,.10))
    root=empty(collection,ids["Root"])
    torso=empty(collection,ids["Torso"],root,(0,0,.65*s))
    ellipsoid(collection,ids["Body"],torso,(0,0,.22*s),(.20*s,.14*s,.30*s),body)
    ellipsoid(collection,ids["Head"],torso,(0,0,.61*s),(.17*s,.15*s,.20*s),skin)
    for side,sign in (("L",-1),("R",1)):
        ellipsoid(collection,ids["Leg"+side],root,(sign*.11*s,0,.34*s),(.083*s,.09*s,.30*s),leg)
        ellipsoid(collection,ids["Foot"+side],root,(sign*.11*s,-.035*s,.055*s),(.09*s,.13*s,.055*s),leg)
    ellipsoid(collection,ids["FreeArm"],torso,(-.24*s,0,.18*s),(.065*s,.067*s,.23*s),body)
    shoulder=empty(collection,ids["Shoulder"],torso,(.20*s,0,.36*s))
    upper=.33*s;fore=.31*s;elbow=empty(collection,ids["Elbow"],shoulder,(upper,0,0))
    hand=empty(collection,ids["Hand"],elbow,(fore,0,0))
    ellipsoid(collection,ids["UpperArm"],shoulder,(upper*.5,0,0),(upper*.55,.065*s,.065*s),body)
    ellipsoid(collection,ids["Forearm"],elbow,(fore*.5,0,0),(fore*.55,.052*s,.052*s),skin)
    ellipsoid(collection,ids["Finger"],hand,(.09*s,0,0),(.13*s,.035*s,.037*s),skin)
    marker=ellipsoid(collection,ids["Target"],root,(tx,0,tz),(.07*s,.07*s,.07*s),target_mat)
    span=last-first;beats=[first,first+round(.19*span),first+round(.38*span),first+round(.64*span),first+round(.83*span),last]
    # torso lean, extension weight, authored rest elbow bend.
    poses=[(0,0),(-10,0),(8,1),(8,1),(-3,.14),(0,0)]
    for i in range(5):
        for f in range(beats[i],beats[i+1]+1):
            u=ease((f-beats[i])/(beats[i+1]-beats[i]))
            beta=math.radians(poses[i][0]+(poses[i+1][0]-poses[i][0])*u)
            extension=poses[i][1]+(poses[i+1][1]-poses[i][1])*u
            # World shoulder coordinates under fixed root and torso Y rotation.
            sx=.20*s*math.cos(beta)+.36*s*math.sin(beta)
            sz=.65*s-.20*s*math.sin(beta)+.36*s*math.cos(beta)
            desired=-math.atan2(tz-sz,tx-sx)-beta
            rest_arm=math.radians(57);rest_elbow=math.radians(-28)
            torso.rotation_euler=(0,beta,0)
            shoulder.rotation_euler=(0,rest_arm*(1-extension)+desired*extension,0)
            elbow.rotation_euler=(0,rest_elbow*(1-extension),0)
            for o in (torso,shoulder,elbow):o.keyframe_insert("rotation_euler",frame=f,group="Reaction pose")
    for o in (torso,shoulder,elbow):linear(o)
    return {"root":root,"torso":torso,"shoulder":shoulder,"elbow":elbow,"hand":hand,"marker":marker,
            "target":(tx,0,tz),"beats":tuple(beats)}
