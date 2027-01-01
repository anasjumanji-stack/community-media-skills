"""Original synthetic seated planar reach with stationary pelvis; not biomechanics."""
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
    p=m.node_tree.nodes.get("Principled BSDF");p.inputs["Base Color"].default_value=(*color,1);p.inputs["Roughness"].default_value=.73
    return m
def empty(c,name,parent=None,loc=(0,0,0)):
    o=bpy.data.objects.new(name,None);c.objects.link(o);o.parent=parent;o.location=loc;return o
def mesh(c,name,parent,v,f,m,loc=(0,0,0)):
    data=bpy.data.meshes.new(name);data.from_pydata(v,[],f);data.update()
    obj=bpy.data.objects.new(name,data);c.objects.link(obj);obj.parent=parent;obj.location=loc;data.materials.append(m);return obj
def box(c,name,parent,half,loc,m):
    x,y,z=half;v=[(a*x,b*y,d*z) for d in (-1,1) for b in (-1,1) for a in (-1,1)]
    return mesh(c,name,parent,v,[(0,2,3,1),(4,5,7,6),(0,1,5,4),(2,6,7,3),(0,4,6,2),(1,3,7,5)],m,loc)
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
    obj=mesh(c,name,parent,v,f,material)
    for p in obj.data.polygons:p.use_smooth=True
    return obj
def solve(y,z,L,M,s):
    d=math.hypot(y,z)
    if not abs(L-M)+.05*s<=d<=L+M-.015*s:raise ValueError("Authored hand path unreachable or near singularity")
    theta=math.atan2(y,-z)
    a=theta-math.acos(max(-1,min(1,(L*L+d*d-M*M)/(2*L*d))))
    b=math.acos(max(-1,min(1,(d*d-L*L-M*M)/(2*L*M))))
    return a,b
def linear(o):
    action=o.animation_data.action;curves=getattr(action,"fcurves",None)
    if curves is None:
        curves=[]
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:curves.extend(bag.fcurves)
    for curve in curves:
        for p in curve.keyframe_points:p.interpolation="LINEAR"
def create_seated_reach(collection,*,name="SeatedStudy",scale=1.0,target=(.65,.78),lean_degrees=20,frame_start=1,frame_end=96):
    if not isinstance(collection,bpy.types.Collection) or collection.library is not None:raise ValueError("Explicit local collection required")
    if type(name) is not str or re.fullmatch(r"[A-Za-z0-9_-]{1,40}",name) is None:raise ValueError("Invalid name")
    s=num(scale,.4,2)
    if type(target) not in (tuple,list) or len(target)!=2:raise ValueError("Expected explicit target pair")
    forward=num(target[0],.45,1.10)*s;tz=num(target[1],.55,1.2)*s
    lean=math.radians(num(lean_degrees,8,26));first=integer(frame_start,1,100000);last=integer(frame_end,1,100000)
    if not 36<=last-first<=240:raise ValueError("Invalid frame span")
    H=.50*s;shoulder_z=.38*s;L=.32*s;M=.30*s
    rest_y=-.23*s;rest_z=.63*s
    span=last-first;beats=[first,first+round(.18*span),first+round(.40*span),first+round(.62*span),first+round(.84*span),last]
    poses=[(0,0),(.48*lean,.10),(lean,1),(lean,1),(.20*lean,.08),(0,0)]
    plan={}
    # Validate every target/pose before creation. Inverse torso rotation keeps arm solve local.
    for i in range(5):
        for f in range(beats[i],beats[i+1]+1):
            u=ease((f-beats[i])/(beats[i+1]-beats[i]))
            beta,q=[a+(b-a)*u for a,b in zip(poses[i],poses[i+1])]
            y=rest_y+(-forward-rest_y)*q;z=rest_z+(tz-rest_z)*q
            dy=y;dz=z-H
            ly=math.cos(beta)*dy+math.sin(beta)*dz
            lz=-math.sin(beta)*dy+math.cos(beta)*dz-shoulder_z
            a,b=solve(ly,lz,L,M,s);plan[f]={"lean":beta,"shoulder":a,"elbow":b,"target":(0,y,z)}
    keys=("Pelvis","TorsoPivot","Body","Head","Shoulder","Elbow","HandJoint","UpperArm","Forearm","Hand","ChairSeat","ChairBack",
          "ChairLegL","ChairLegR","ThighL","ThighR","ShinL","ShinR","FootL","FootR","Prop","Marker")
    ids={k:f"{name}_{k}" for k in keys};mids=[name+"_BodyMat",name+"_SkinMat",name+"_LegMat",name+"_ChairMat",name+"_PropMat"]
    if any(bpy.data.objects.get(x) or bpy.data.meshes.get(x) for x in ids.values()) or any(bpy.data.materials.get(x) for x in mids):raise ValueError("Existing data conflict")
    body=mat(mids[0],(.15,.34,.40));skin=mat(mids[1],(.55,.31,.17));leg=mat(mids[2],(.25,.24,.23));chair=mat(mids[3],(.40,.25,.13));prop_mat=mat(mids[4],(.56,.36,.16))
    pelvis=empty(collection,ids["Pelvis"],loc=(0,0,H));torso=empty(collection,ids["TorsoPivot"],pelvis)
    ellipsoid(collection,ids["Body"],torso,(0,0,.21*s),(.22*s,.14*s,.29*s),body)
    ellipsoid(collection,ids["Head"],torso,(0,0,.59*s),(.17*s,.15*s,.20*s),skin)
    shoulder=empty(collection,ids["Shoulder"],torso,(0,0,shoulder_z))
    elbow=empty(collection,ids["Elbow"],shoulder,(0,0,-L));hand=empty(collection,ids["HandJoint"],elbow,(0,0,-M))
    ellipsoid(collection,ids["UpperArm"],shoulder,(0,0,-L*.5),(.065*s,.064*s,L*.55),body)
    ellipsoid(collection,ids["Forearm"],elbow,(0,0,-M*.5),(.050*s,.051*s,M*.55),skin)
    ellipsoid(collection,ids["Hand"],hand,(0,0,0),(.051*s,.057*s,.06*s),skin)
    box(collection,ids["ChairSeat"],None,(.27*s,.23*s,.04*s),(0,.035*s,H-.085*s),chair)
    box(collection,ids["ChairBack"],None,(.27*s,.045*s,.35*s),(0,.27*s,H+.22*s),chair)
    for side,sgn in (("L",-1),("R",1)):
        box(collection,ids["ChairLeg"+side],None,(.045*s,.08*s,.20*s),(sgn*.19*s,.12*s,.20*s),chair)
        ellipsoid(collection,ids["Thigh"+side],pelvis,(sgn*.105*s,-.17*s,-.025*s),(.078*s,.18*s,.08*s),leg)
        ellipsoid(collection,ids["Shin"+side],pelvis,(sgn*.105*s,-.31*s,-.21*s),(.066*s,.065*s,.21*s),leg)
        ellipsoid(collection,ids["Foot"+side],pelvis,(sgn*.105*s,-.36*s,-H+.065*s),(.086*s,.12*s,.06*s),leg)
    box(collection,ids["Prop"],None,(.12*s,.11*s,.12*s),(0,-forward,tz-.12*s),prop_mat)
    marker=empty(collection,ids["Marker"],loc=(0,-forward,tz))
    for f,row in plan.items():
        torso.rotation_euler=(row["lean"],0,0);shoulder.rotation_euler=(row["shoulder"],0,0);elbow.rotation_euler=(row["elbow"],0,0)
        for obj in (torso,shoulder,elbow):obj.keyframe_insert("rotation_euler",frame=f,group="Seated reach")
    for obj in (torso,shoulder,elbow):linear(obj)
    return {"pelvis":pelvis,"torso":torso,"shoulder":shoulder,"elbow":elbow,"hand":hand,"marker":marker,
            "plan":plan,"beats":tuple(beats),"lengths":(L,M)}
