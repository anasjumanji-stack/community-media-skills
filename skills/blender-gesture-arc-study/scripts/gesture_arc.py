"""Original planar articulated gesture proxy, no external assets."""
import math
import re
import bpy

def number(value,lo,hi,label):
    if type(value) not in (int,float) or not lo<=value<=hi or not math.isfinite(value):
        raise ValueError(f"{label}: invalid number")
    return float(value)

def integer(value,lo,hi,label):
    if type(value) is not int or not lo<=value<=hi:
        raise ValueError(f"{label}: invalid integer")
    return value

def material(name,color):
    mat=bpy.data.materials.new(name);mat.diffuse_color=(*color,1);mat.use_nodes=True
    p=mat.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value=(*color,1);p.inputs["Metallic"].default_value=0
    p.inputs["Roughness"].default_value=.74
    return mat

def empty(collection,name,parent=None,position=(0,0,0)):
    obj=bpy.data.objects.new(name,None);collection.objects.link(obj)
    obj.parent=parent;obj.location=position
    obj.empty_display_size=.06
    return obj

def ellipsoid(collection,name,parent,center,radii,mat):
    a,b,c=radii;cx,cy,cz=center;segments=24;rings=12
    verts=[(cx,cy,cz-c)];faces=[]
    for r in range(1,rings):
        phi=-math.pi/2+math.pi*r/rings
        for k in range(segments):
            theta=2*math.pi*k/segments
            verts.append((cx+a*math.cos(phi)*math.cos(theta),
                          cy+b*math.cos(phi)*math.sin(theta),
                          cz+c*math.sin(phi)))
    top=len(verts);verts.append((cx,cy,cz+c))
    for k in range(segments):
        nxt=(k+1)%segments
        faces.append((0,1+nxt,1+k))
        for r in range(rings-2):
            q=1+r*segments+k;p=1+r*segments+nxt
            faces.append((q,p,p+segments,q+segments))
        start=1+(rings-2)*segments
        faces.append((start+k,start+nxt,top))
    data=bpy.data.meshes.new(name);data.from_pydata(verts,[],faces);data.update()
    obj=bpy.data.objects.new(name,data);collection.objects.link(obj);obj.parent=parent
    data.materials.append(mat)
    for p in data.polygons:p.use_smooth=True
    return obj

def ease(t):
    t=max(0,min(1,t));return t*t*(3-2*t)

def create_gesture_study(collection,*,name="GestureStudy",mode="reach",
                         upper_length=.85,forearm_length=.76,thickness=.13,
                         rest_shoulder=45,rest_elbow=-80,
                         target_shoulder=-12,target_elbow=-12,
                         frame_start=1,frame_end=96,hold_fraction=.2,key_step=2):
    """Create independent synthetic arm, pivot hierarchy and bounded keyframed gesture."""
    if not isinstance(collection,bpy.types.Collection) or collection.library is not None:
        raise ValueError("Explicit local collection required")
    if type(name) is not str or re.fullmatch(r"[A-Za-z0-9_-]{1,40}",name) is None:
        raise ValueError("Invalid study name")
    if mode not in ("reach","point"):raise ValueError("Invalid mode")
    upper=number(upper_length,.2,3.2,"upper_length");forearm=number(forearm_length,.2,3.2,"forearm_length")
    radius=number(thickness,.05,.25,"thickness")*min(upper,forearm)
    sa=number(rest_shoulder,-120,120,"rest_shoulder");ea=number(rest_elbow,-150,150,"rest_elbow")
    sb=number(target_shoulder,-120,120,"target_shoulder");eb=number(target_elbow,-150,150,"target_elbow")
    first=integer(frame_start,1,100000,"frame_start");last=integer(frame_end,1,100000,"frame_end")
    step=integer(key_step,1,8,"key_step");hold=number(hold_fraction,.10,.40,"hold_fraction")
    if not 24<=last-first<=360:raise ValueError("Frame span must be 24..360")
    transition=round((last-first)*(1-hold)/2)
    if transition<4*step:raise ValueError("Gesture transition undersampled")
    if abs(sa-sb)+abs(ea-eb)<1:raise ValueError("Rest and target angles need a distinct gesture")
    ids={s:f"{name}_{s}" for s in ("Root","Shoulder","Elbow","HandJoint","EndEffector",
                                    "Upper","Forearm","ShoulderCap","ElbowCap","Palm","FingerProxy")}
    mats={s:f"{name}_{s}" for s in ("UpperColor","ForearmColor","HandColor")}
    if any(bpy.data.objects.get(n) or bpy.data.meshes.get(n) for n in ids.values()) or any(bpy.data.materials.get(n) for n in mats.values()):
        raise ValueError("Study name conflicts with existing data")
    a=material(mats["UpperColor"],(.10,.30,.39));b=material(mats["ForearmColor"],(.17,.38,.45))
    c=material(mats["HandColor"],(.54,.32,.16))
    root=empty(collection,ids["Root"])
    shoulder=empty(collection,ids["Shoulder"],root)
    elbow=empty(collection,ids["Elbow"],shoulder,(upper,0,0))
    hand=empty(collection,ids["HandJoint"],elbow,(forearm,0,0))
    endpoint=empty(collection,ids["EndEffector"],hand,(0,0,0))
    ellipsoid(collection,ids["Upper"],shoulder,(upper/2,0,0),(upper*.55,radius,radius),a)
    ellipsoid(collection,ids["Forearm"],elbow,(forearm/2,0,0),(forearm*.55,radius*.83,radius*.85),b)
    ellipsoid(collection,ids["ShoulderCap"],root,(0,0,0),(radius*1.12,radius*1.12,radius*1.12),a)
    ellipsoid(collection,ids["ElbowCap"],elbow,(0,0,0),(radius*.95,radius*.95,radius*.95),b)
    ellipsoid(collection,ids["Palm"],hand,(radius*.83,0,0),(radius*1.25,radius*.66,radius*.88),c)
    if mode=="point":
        ellipsoid(collection,ids["FingerProxy"],hand,(radius*2.5,0,radius*.28),
                  (radius*1.37,radius*.27,radius*.30),c)
    else:
        ellipsoid(collection,ids["FingerProxy"],hand,(radius*1.9,0,radius*.08),
                  (radius*.78,radius*.48,radius*.69),c)
    extend=first+transition;return_start=last-transition
    frames=sorted(set(range(first,last+1,step))|{first,extend,return_start,last})
    for f in frames:
        if f<=extend:q=ease((f-first)/transition)
        elif f>=return_start:q=ease((last-f)/transition)
        else:q=1.0
        shoulder.rotation_euler=(0,math.radians(sa+(sb-sa)*q),0)
        elbow.rotation_euler=(0,math.radians(ea+(eb-ea)*q),0)
        hand.rotation_euler=(0,math.radians(-8*q if mode=="point" else -3*q),0)
        for obj in (shoulder,elbow,hand):obj.keyframe_insert("rotation_euler",frame=f,group="Gesture arc")
    for obj in (shoulder,elbow,hand):
        action=obj.animation_data.action
        curves=getattr(action,"fcurves",None)
        if curves is None:
            curves=[]
            for layer in action.layers:
                for strip in layer.strips:
                    for bag in strip.channelbags:curves.extend(bag.fcurves)
        for curve in curves:
            for point in curve.keyframe_points:point.interpolation="LINEAR"
    return {"root":root,"shoulder":shoulder,"elbow":elbow,"hand":hand,"end_effector":endpoint,
            "extension_frame":extend,"return_frame":return_start}
