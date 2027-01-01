"""Original toy four-finger curl with separate 3-link pivots; not medical biomechanics."""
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
    p=m.node_tree.nodes.get("Principled BSDF");p.inputs["Base Color"].default_value=(*color,1);p.inputs["Roughness"].default_value=.76
    return m
def empty(c,name,parent=None,loc=(0,0,0)):
    o=bpy.data.objects.new(name,None);c.objects.link(o);o.parent=parent;o.location=loc;return o
def ellipsoid(c,name,parent,center,radii,material):
    a,b,d=radii;cx,cy,cz=center;segments=16;rings=10;v=[(cx,cy,cz-d)];f=[]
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
    o=bpy.data.objects.new(name,data);c.objects.link(o);o.parent=parent;data.materials.append(material)
    for p in data.polygons:p.use_smooth=True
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
def create_hand_curl(collection,*,name="GloveStudy",scale=1.0,curl_strength=.85,stagger_frames=2,frame_start=1,frame_end=81):
    if not isinstance(collection,bpy.types.Collection) or collection.library is not None:raise ValueError("Explicit local collection required")
    if type(name) is not str or re.fullmatch(r"[A-Za-z0-9_-]{1,40}",name) is None:raise ValueError("Invalid name")
    s=num(scale,.4,2);strength=num(curl_strength,.60,1);stagger=integer(stagger_frames,0,4)
    first=integer(frame_start,1,100000);last=integer(frame_end,1,100000);span=last-first
    if not 36<=span<=240:raise ValueError("Invalid frame span")
    begin=first+round(.10*span);hold=first+round(.43*span);release=first+round(.65*span)
    if hold-(begin+3*stagger)<4 or last-(release+3*stagger)<4:raise ValueError("Stagger leaves inadequate timing")
    keys=["Root","Palm"]+[f"F{i}_{k}" for i in range(4) for k in ("J0","J1","J2","Link0","Link1","Link2","Tip","Marker")]
    ids={k:f"{name}_{k}" for k in keys};mids=[name+"_PalmMat",name+"_FingerMat"]
    if any(bpy.data.objects.get(x) or bpy.data.meshes.get(x) for x in ids.values()) or any(bpy.data.materials.get(x) for x in mids):raise ValueError("Existing data conflict")
    pm=mat(mids[0],(.18,.34,.43));fm=mat(mids[1],(.35,.50,.54))
    root=empty(collection,ids["Root"]);palm=ellipsoid(collection,ids["Palm"],root,(0,0,.06*s),(.205*s,.09*s,.22*s),pm)
    angles=[math.radians(a*strength) for a in (55,75,50)]
    groups=[];tips=[];markers=[];lengths=[]
    for i,ratio in enumerate((.88,1.0,1.05,.82)):
        x=(-.15+.10*i)*s;z=.21*s;L=tuple(v*s*ratio for v in (.18,.145,.115));lengths.append(L)
        joints=[empty(collection,ids[f"F{i}_J0"],root,(x,0,z))]
        for k in (1,2):joints.append(empty(collection,ids[f"F{i}_J{k}"],joints[-1],(0,0,L[k-1])))
        for k,joint in enumerate(joints):
            ellipsoid(collection,ids[f"F{i}_Link{k}"],joint,(0,0,L[k]*.5),(.038*s,.038*s,L[k]*.57),fm)
        tip=empty(collection,ids[f"F{i}_Tip"],joints[-1],(0,0,L[-1]));tips.append(tip);groups.append(tuple(joints))
        # Fixed proxy equals mathematically declared curled tip; not a palm collision point.
        y=0;zz=z;acc=0
        for ln,a in zip(L,angles):
            acc+=a;y-=ln*math.sin(acc);zz+=ln*math.cos(acc)
        markers.append(empty(collection,ids[f"F{i}_Marker"],root,(x,y,zz)))
        start=begin+i*stagger;end_release=release+i*stagger
        for f in range(first,last+1):
            if f<start:q=0
            elif f<=hold:q=ease((f-start)/(hold-start))
            elif f<end_release:q=1
            else:q=1-ease((f-end_release)/(last-end_release))
            for k,joint in enumerate(joints):
                joint.rotation_euler=(angles[k]*q,0,0)
                joint.keyframe_insert("rotation_euler",frame=f,group="Independent finger curl")
        for joint in joints:linear(joint)
    return {"root":root,"palm":palm,"joints":tuple(groups),"tips":tuple(tips),"markers":tuple(markers),"lengths":tuple(lengths),
            "frame_start":first,"frame_end":last,"hold":hold,"release":release}
