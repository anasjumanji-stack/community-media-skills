"""Original two-hand carrying pose with authored articulated walking proxy."""
import math,re
import bpy
from mathutils import Vector

def num(v,lo,hi):
    if type(v) not in (int,float) or not lo<=v<=hi or not math.isfinite(v):raise ValueError("Invalid finite number")
    return float(v)
def integer(v,lo,hi):
    if type(v) is not int or not lo<=v<=hi:raise ValueError("Invalid integer")
    return v
def mat(name,color):
    m=bpy.data.materials.new(name);m.diffuse_color=(*color,1);m.use_nodes=True
    p=m.node_tree.nodes.get("Principled BSDF");p.inputs["Base Color"].default_value=(*color,1);p.inputs["Roughness"].default_value=.72
    return m
def empty(c,name,parent=None,loc=(0,0,0)):
    o=bpy.data.objects.new(name,None);c.objects.link(o);o.parent=parent;o.location=loc;return o
def mesh(c,name,parent,v,f,m):
    data=bpy.data.meshes.new(name);data.from_pydata(v,[],f);data.update()
    o=bpy.data.objects.new(name,data);c.objects.link(o);o.parent=parent;data.materials.append(m);return o
def ellipsoid(c,name,parent,center,radii,m):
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
    o=mesh(c,name,parent,v,f,m)
    for p in o.data.polygons:p.use_smooth=True
    return o
def box(c,name,parent,half,m):
    x,y,z=half;v=[(a*x,b*y,d*z) for d in (-1,1) for b in (-1,1) for a in (-1,1)]
    return mesh(c,name,parent,v,[(0,2,3,1),(4,5,7,6),(0,1,5,4),(2,6,7,3),(0,4,6,2),(1,3,7,5)],m)
def linear(o):
    action=o.animation_data.action;curves=getattr(action,"fcurves",None)
    if curves is None:
        curves=[]
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:curves.extend(bag.fcurves)
    for curve in curves:
        for p in curve.keyframe_points:p.interpolation="LINEAR"
def create_carry_study(collection,*,name="CarryStudy",scale=1.0,distance=1.0,cycles=2,
                       stride_degrees=21,frame_start=1,frame_end=81):
    if not isinstance(collection,bpy.types.Collection) or collection.library is not None:raise ValueError("Explicit local collection required")
    if type(name) is not str or re.fullmatch(r"[A-Za-z0-9_-]{1,40}",name) is None:raise ValueError("Invalid name")
    s=num(scale,.4,2);dist=num(distance,.2,3);n=integer(cycles,1,6);stride=math.radians(num(stride_degrees,12,28))
    first=integer(frame_start,1,100000);last=integer(frame_end,1,100000)
    if not 36<=last-first<=240 or (last-first)/n<8 or dist/n>.9*s:raise ValueError("Unsupported stride span or distance")
    names=["Root","Body","Head","PropPivot","Box"]+[side+suffix for side in ("L","R") for suffix in ("Hip","Knee","Ankle","Thigh","Shin","Foot","Shoulder","Elbow","HandJoint","UpperArm","Forearm","Hand","Contact")]
    ids={k:f"{name}_{k}" for k in names};mids=[name+"_BodyMat",name+"_LegMat",name+"_SkinMat",name+"_PropMat"]
    if any(bpy.data.objects.get(x) or bpy.data.meshes.get(x) for x in ids.values()) or any(bpy.data.materials.get(x) for x in mids):raise ValueError("Existing data conflict")
    body=mat(mids[0],(.12,.31,.38));leg=mat(mids[1],(.23,.24,.25));skin=mat(mids[2],(.55,.32,.17));prop_mat=mat(mids[3],(.45,.24,.11))
    root=empty(collection,ids["Root"])
    ellipsoid(collection,ids["Body"],root,(0,0,.25*s),(.23*s,.15*s,.31*s),body)
    ellipsoid(collection,ids["Head"],root,(0,0,.65*s),(.18*s,.15*s,.20*s),skin)
    prop=empty(collection,ids["PropPivot"],root,(0,-.48*s,.28*s))
    box(collection,ids["Box"],prop,(.23*s,.16*s,.14*s),prop_mat)
    L=.30*s;F=.052*s;legs=[];feet=[];hands=[];contacts=[]
    for side,sign in (("L",-1),("R",1)):
        hip=empty(collection,ids[side+"Hip"],root,(sign*.115*s,0,0))
        knee=empty(collection,ids[side+"Knee"],hip,(0,0,-L));ankle=empty(collection,ids[side+"Ankle"],knee,(0,0,-L))
        ellipsoid(collection,ids[side+"Thigh"],hip,(0,0,-L/2),(.075*s,.074*s,L*.56),leg)
        ellipsoid(collection,ids[side+"Shin"],knee,(0,0,-L/2),(.064*s,.063*s,L*.55),leg)
        feet.append(ellipsoid(collection,ids[side+"Foot"],ankle,(0,-.045*s,-F),(.08*s,.12*s,F),leg))
        legs.append((hip,knee,ankle))
        # Separate articulated endpoint hierarchy solved exactly from authored shoulder/elbow/prop-contact coordinates.
        shoulder_pos=Vector((sign*.22*s,0,.42*s))
        elbow_pos=Vector((sign*.33*s,-.20*s,.21*s))
        contact_pos=Vector((sign*.23*s,-.48*s,.28*s))
        q1=(elbow_pos-shoulder_pos).to_track_quat("-Z","Y")
        q2=(contact_pos-elbow_pos).to_track_quat("-Z","Y")
        l1=(elbow_pos-shoulder_pos).length;l2=(contact_pos-elbow_pos).length
        sh=empty(collection,ids[side+"Shoulder"],root,shoulder_pos);sh.rotation_mode="QUATERNION";sh.rotation_quaternion=q1
        el=empty(collection,ids[side+"Elbow"],sh,(0,0,-l1));el.rotation_mode="QUATERNION";el.rotation_quaternion=q1.inverted()@q2
        ellipsoid(collection,ids[side+"UpperArm"],sh,(0,0,-l1*.5),(.065*s,.065*s,l1*.55),body)
        ellipsoid(collection,ids[side+"Forearm"],el,(0,0,-l2*.5),(.051*s,.051*s,l2*.55),skin)
        hand=empty(collection,ids[side+"HandJoint"],el,(0,0,-l2))
        ellipsoid(collection,ids[side+"Hand"],hand,(0,0,0),(.047*s,.052*s,.06*s),skin)
        contact=empty(collection,ids[side+"Contact"],prop,(sign*.23*s,0,0))
        hands.append(hand);contacts.append(contact)
    for frame in range(first,last+1):
        u=(frame-first)/(last-first);phi=2*math.pi*n*u
        angles=[]
        for i in (0,1):
            ph=phi+i*math.pi
            hip_angle=stride*math.sin(ph)
            knee_angle=-.68*stride*max(0,math.sin(ph+.8))
            angles.append((hip_angle,knee_angle))
        extents=[L*math.cos(a)+L*math.cos(a+b)+2*F for a,b in angles]
        root.location=(0,-dist*u,max(extents));root.keyframe_insert("location",frame=frame,group="Carry root")
        for (hip,knee,ankle),(a,b) in zip(legs,angles):
            hip.rotation_euler=(a,0,0);knee.rotation_euler=(b,0,0);ankle.rotation_euler=(-a-b,0,0)
            for o in (hip,knee,ankle):o.keyframe_insert("rotation_euler",frame=frame,group="Carry stride")
    for o in [root,*[j for group in legs for j in group]]:linear(o)
    return {"root":root,"prop":prop,"hands":tuple(hands),"contacts":tuple(contacts),"legs":tuple(legs),"feet":tuple(feet),
            "frame_start":first,"frame_end":last,"distance":dist}
