"""Original synthetic articulated jump blocking study, not physical simulation."""
import math
import re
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
    o=bpy.data.objects.new(name,None);c.objects.link(o);o.parent=parent;o.location=loc
    return o
def ellipsoid(collection,name,parent,center,radii,material):
    a,b,c=radii;cx,cy,cz=center;rings=10;segments=20;verts=[(cx,cy,cz-c)];faces=[]
    for j in range(1,rings):
        phi=-math.pi/2+math.pi*j/rings
        for i in range(segments):
            theta=2*math.pi*i/segments
            verts.append((cx+a*math.cos(phi)*math.cos(theta),cy+b*math.cos(phi)*math.sin(theta),cz+c*math.sin(phi)))
    top=len(verts);verts.append((cx,cy,cz+c))
    for i in range(segments):
        ni=(i+1)%segments;faces.append((0,1+ni,1+i))
        for j in range(rings-2):
            q=1+j*segments+i;p=1+j*segments+ni;faces.append((q,p,p+segments,q+segments))
        start=1+(rings-2)*segments;faces.append((start+i,start+ni,top))
    mesh=bpy.data.meshes.new(name);mesh.from_pydata(verts,[],faces);mesh.update()
    o=bpy.data.objects.new(name,mesh);collection.objects.link(o);o.parent=parent;mesh.materials.append(material)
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
def create_jump_study(collection,*,name="JumpStudy",scale=1.0,height=.55,crouch_degrees=38,
                       frame_start=1,frame_end=81):
    if not isinstance(collection,bpy.types.Collection) or collection.library is not None:raise ValueError("Explicit local collection required")
    if type(name) is not str or re.fullmatch(r"[A-Za-z0-9_-]{1,40}",name) is None:raise ValueError("Invalid name")
    s=num(scale,.4,2);height=num(height,.08,2);crouch=num(crouch_degrees,20,50)
    first=integer(frame_start,1,100000);last=integer(frame_end,1,100000)
    if not 36<=last-first<=240:raise ValueError("Invalid animation span")
    suffix=["Root","TorsoPivot","Body","Head"]+[side+k for side in ("L","R") for k in ("Hip","Knee","Ankle","Thigh","Shin","Foot","ArmPivot","Arm","Hand")]
    ids={k:f"{name}_{k}" for k in suffix};mids=[name+"_BodyMat",name+"_LegMat",name+"_SkinMat"]
    if any(bpy.data.objects.get(x) or bpy.data.meshes.get(x) for x in ids.values()) or any(bpy.data.materials.get(x) for x in mids):raise ValueError("Existing data conflict")
    body=mat(mids[0],(.13,.33,.39));leg=mat(mids[1],(.25,.24,.22));skin=mat(mids[2],(.54,.30,.15))
    root=empty(collection,ids["Root"]);torso=empty(collection,ids["TorsoPivot"],root)
    ellipsoid(collection,ids["Body"],torso,(0,0,.24*s),(.23*s,.15*s,.32*s),body)
    ellipsoid(collection,ids["Head"],torso,(0,0,.65*s),(.18*s,.15*s,.20*s),skin)
    L=.30*s;F=.052*s
    legs=[];arms=[];feet=[]
    for side,sgn in (("L",-1),("R",1)):
        hip=empty(collection,ids[side+"Hip"],root,(sgn*.115*s,0,0))
        knee=empty(collection,ids[side+"Knee"],hip,(0,0,-L))
        ankle=empty(collection,ids[side+"Ankle"],knee,(0,0,-L))
        ellipsoid(collection,ids[side+"Thigh"],hip,(0,0,-L*.5),(.075*s,.074*s,L*.56),leg)
        ellipsoid(collection,ids[side+"Shin"],knee,(0,0,-L*.5),(.064*s,.063*s,L*.55),leg)
        feet.append(ellipsoid(collection,ids[side+"Foot"],ankle,(0,-.045*s,-F),(.082*s,.125*s,F),leg))
        legs.append((hip,knee,ankle))
        arm=empty(collection,ids[side+"ArmPivot"],torso,(sgn*.22*s,0,.39*s))
        ellipsoid(collection,ids[side+"Arm"],arm,(0,0,-.14*s),(.065*s,.065*s,.16*s),body)
        ellipsoid(collection,ids[side+"Hand"],arm,(0,0,-.30*s),(.055*s,.055*s,.067*s),skin)
        arms.append(arm)
    span=last-first;beats=[first,first+round(.20*span),first+round(.32*span),first+round(.52*span),
                           first+round(.72*span),first+round(.84*span),last]
    # pose tuples: leg bend, torso lean, arm swing. Ground clearance independent.
    values=[(5,0,5),(crouch,20,-32),(8,-6,105),(crouch*.72,4,75),(8,0,20),(crouch*.88,18,-16),(5,0,5)]
    launch,land=beats[2],beats[4]
    for i in range(6):
        for f in range(beats[i],beats[i+1]+1):
            u=ease((f-beats[i])/(beats[i+1]-beats[i]))
            a,lean,arm=[math.radians(x+(y-x)*u) for x,y in zip(values[i],values[i+1])]
            t=(f-launch)/(land-launch)
            clearance=4*height*t*(1-t) if 0<t<1 else 0
            root.location=(0,0,2*L*math.cos(a)+2*F+clearance)
            torso.rotation_euler=(lean,0,0)
            root.keyframe_insert("location",frame=f,group="Jump root")
            torso.keyframe_insert("rotation_euler",frame=f,group="Jump torso")
            for hip,knee,ankle in legs:
                hip.rotation_euler=(a,0,0);knee.rotation_euler=(-2*a,0,0);ankle.rotation_euler=(a,0,0)
                for o in (hip,knee,ankle):o.keyframe_insert("rotation_euler",frame=f,group="Jump legs")
            for arm_obj in arms:
                arm_obj.rotation_euler=(arm,0,0);arm_obj.keyframe_insert("rotation_euler",frame=f,group="Jump arms")
    for o in [root,torso,*arms,*[v for group in legs for v in group]]:linear(o)
    return {"root":root,"torso":torso,"legs":tuple(legs),"arms":tuple(arms),"feet":tuple(feet),
            "beats":tuple(beats),"launch":launch,"land":land,"height":height}
