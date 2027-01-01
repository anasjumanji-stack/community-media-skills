"""Original nested telescoping prop with explicit bounded overlap; not simulation."""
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
    p=m.node_tree.nodes.get("Principled BSDF");p.inputs["Base Color"].default_value=(*color,1);p.inputs["Roughness"].default_value=.58
    return m
def empty(c,name,parent=None,loc=(0,0,0)):
    o=bpy.data.objects.new(name,None);c.objects.link(o);o.parent=parent;o.location=loc;return o
def section(c,name,parent,length,half,inner,material):
    verts=[];faces=[]
    corners=[(-1,-1),(1,-1),(1,1),(-1,1)]
    for x in (0,length):
        verts.extend((x,half*y,half*z) for y,z in corners)
    if inner:
        for x in (0,length):verts.extend((x,inner*y,inner*z) for y,z in corners)
        for i in range(4):
            j=(i+1)%4
            faces.extend([(i,j,j+4,i+4),(i+8,i+12,j+12,j+8),(i,i+8,j+8,j),(i+4,j+4,j+12,i+12)])
    else:
        for i in range(4):
            j=(i+1)%4;faces.append((i,j,j+4,i+4))
        faces.append((3,2,1,0));faces.append((4,5,6,7))
    data=bpy.data.meshes.new(name);data.from_pydata(verts,[],faces);data.update()
    o=bpy.data.objects.new(name,data);c.objects.link(o);o.parent=parent;data.materials.append(material)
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
def create_telescope_study(collection,*,name="TelescopeStudy",base_length=1.4,width=.4,
                            min_overlap=.20,reach_fraction=.85,frame_start=1,frame_end=96,hold_fraction=.2):
    if not isinstance(collection,bpy.types.Collection) or collection.library is not None:raise ValueError("Explicit local collection required")
    if type(name) is not str or re.fullmatch(r"[A-Za-z0-9_-]{1,40}",name) is None:raise ValueError("Invalid name")
    L=num(base_length,.3,4);width=num(width,.12,1.2);overlap=num(min_overlap,.15,.45)*L
    fraction=num(reach_fraction,.2,1);hold=num(hold_fraction,.1,.4)
    first=integer(frame_start,1,100000);last=integer(frame_end,1,100000)
    if not 24<=last-first<=360 or width>L:raise ValueError("Invalid span or width")
    ids={k:f"{name}_{k}" for k in ("Root","Outer","MidPivot","Middle","InnerPivot","Inner","Tip")}
    mids=[name+"_OuterMat",name+"_MiddleMat",name+"_InnerMat"]
    if any(bpy.data.objects.get(x) or bpy.data.meshes.get(x) for x in ids.values()) or any(bpy.data.materials.get(x) for x in mids):raise ValueError("Existing data conflict")
    lengths=(L,.82*L,.69*L);rest=.05*L
    max_mid=L-overlap;max_inner=lengths[1]-overlap
    # Offsets are relative to parent sleeve, extension never exceeds minimum nominal overlap.
    target_mid=rest+(max_mid-rest)*fraction;target_inner=rest+(max_inner-rest)*fraction
    root=empty(collection,ids["Root"])
    middle_pivot=empty(collection,ids["MidPivot"],root,(rest,0,0))
    inner_pivot=empty(collection,ids["InnerPivot"],middle_pivot,(rest,0,0))
    tip=empty(collection,ids["Tip"],inner_pivot,(lengths[2],0,0))
    outer=section(collection,ids["Outer"],root,lengths[0],width*.5,width*.40,mat(mids[0],(.14,.34,.42)))
    middle=section(collection,ids["Middle"],middle_pivot,lengths[1],width*.36,width*.29,mat(mids[1],(.40,.49,.49)))
    inner=section(collection,ids["Inner"],inner_pivot,lengths[2],width*.24,0,mat(mids[2],(.63,.42,.20)))
    transition=round((last-first)*(1-hold)/2);extend=first+transition;return_frame=last-transition
    for f in range(first,last+1):
        if f<=extend:q=ease((f-first)/transition)
        elif f>=return_frame:q=ease((last-f)/transition)
        else:q=1
        middle_pivot.location=(rest+(target_mid-rest)*q,0,0)
        inner_pivot.location=(rest+(target_inner-rest)*q,0,0)
        for obj in (middle_pivot,inner_pivot):obj.keyframe_insert("location",frame=f,group="Telescoping reach")
    linear(middle_pivot);linear(inner_pivot)
    return {"root":root,"outer":outer,"middle":middle,"inner":inner,"middle_pivot":middle_pivot,"inner_pivot":inner_pivot,"end_effector":tip,
            "lengths":lengths,"min_overlap":overlap,"frame_start":first,"frame_end":last,
            "extend_frame":extend,"return_frame":return_frame,"rest_reach":2*rest+lengths[2],
            "target_reach":target_mid+target_inner+lengths[2]}
