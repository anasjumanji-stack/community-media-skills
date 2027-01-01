"""Original pot/lid removable vertical lift and tilt with authored rim clearance."""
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
    p=m.node_tree.nodes.get("Principled BSDF");p.inputs["Base Color"].default_value=(*color,1);p.inputs["Roughness"].default_value=.60
    return m
def mesh(c,name,parent,v,f,m):
    data=bpy.data.meshes.new(name);data.from_pydata(v,[],f);data.update()
    o=bpy.data.objects.new(name,data);c.objects.link(o);o.parent=parent;data.materials.append(m);return o
def lathe(c,name,parent,profile,m,n=48):
    # Positive-radius profile rings, connected side faces, solid end caps at endpoint heights.
    v=[];f=[]
    for r,z in profile:
        v.extend((r*math.cos(2*math.pi*k/n),r*math.sin(2*math.pi*k/n),z) for k in range(n))
    for j in range(len(profile)-1):
        for i in range(n):
            ni=(i+1)%n;q=j*n+i;p=j*n+ni;f.append((q,p,p+n,q+n))
    bottom=len(v);v.append((0,0,profile[0][1]));top=len(v);v.append((0,0,profile[-1][1]))
    start=(len(profile)-1)*n
    for i in range(n):
        ni=(i+1)%n;f.append((bottom,ni,i));f.append((top,start+i,start+ni))
    o=mesh(c,name,parent,v,f,m)
    # Keep side smooth while broad top/bottom surfaces retain defined geometry.
    for p in o.data.polygons:p.use_smooth=True
    return o,v
def linear(o):
    action=o.animation_data.action;curves=getattr(action,"fcurves",None)
    if curves is None:
        curves=[]
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:curves.extend(bag.fcurves)
    for curve in curves:
        for p in curve.keyframe_points:p.interpolation="LINEAR"
def create_lid_study(collection,*,name="LidStudy",radius=.5,pot_height=.65,wall=.055,
                     lift=.50,tilt_degrees=25,frame_start=1,frame_end=96):
    if not isinstance(collection,bpy.types.Collection) or collection.library is not None:raise ValueError("Explicit local collection required")
    if type(name) is not str or re.fullmatch(r"[A-Za-z0-9_-]{1,40}",name) is None:raise ValueError("Invalid name")
    r=num(radius,.15,1.2);h=num(pot_height,.15,2);w=num(wall,.02,.12)
    lift=num(lift,.10,1.5);tilt=math.radians(num(tilt_degrees,10,45))
    first=integer(frame_start,1,100000);last=integer(frame_end,1,100000)
    if w>.20*min(r,h) or not 32<=last-first<=360:raise ValueError("Invalid wall thickness or frame span")
    ids={k:f"{name}_{k}" for k in ("Pot","LidPivot","Lid","Knob")};mids=[name+"_PotMat",name+"_LidMat",name+"_KnobMat"]
    if any(bpy.data.objects.get(x) or bpy.data.meshes.get(x) for x in ids.values()) or any(bpy.data.materials.get(x) for x in mids):raise ValueError("Existing data conflict")
    a=mat(mids[0],(.35,.15,.087));b=mat(mids[1],(.42,.23,.12));c=mat(mids[2],(.19,.13,.09))
    profile=[(.68*r,0),(.81*r,.07*h),(.97*r,.80*h),(r,h),
             (r-w,h),(.97*r-w,.80*h),(.74*r-w,w*1.5)]
    pot,_=lathe(collection,ids["Pot"],None,profile,a)
    pivot=bpy.data.objects.new(ids["LidPivot"],None);collection.objects.link(pivot)
    thick=.09*r
    lid,verts=lathe(collection,ids["Lid"],pivot,[(1.035*r,0),(1.035*r,thick),(.87*r,thick*1.3),(.45*r,thick*2.15),(.05*r,thick*2.4)],b)
    knob,_=lathe(collection,ids["Knob"],pivot,[(.08*r,thick*2.4),(.12*r,thick*3.0),(.13*r,thick*3.8),(.08*r,thick*4.2)],c,n=28)
    span=last-first;beats=[first,first+round(.12*span),first+round(.32*span),first+round(.48*span),
                           first+round(.62*span),first+round(.78*span),first+round(.90*span),last]
    poses=[(0,0),(0,0),(lift,0),(lift,tilt),(lift,tilt),(lift,0),(0,0),(0,0)]
    for i in range(7):
        for f in range(beats[i],beats[i+1]+1):
            u=ease((f-beats[i])/(beats[i+1]-beats[i]))
            clear,angle=[x+(y-x)*u for x,y in zip(poses[i],poses[i+1])]
            # Actual lid vertex minimum in rotated local geometry. No collision claim.
            low=min(-math.sin(angle)*x+math.cos(angle)*z for x,y,z in verts)
            pivot.location=(0,0,h+clear-low);pivot.rotation_euler=(0,angle,0)
            pivot.keyframe_insert("location",frame=f,group="Lid lift")
            pivot.keyframe_insert("rotation_euler",frame=f,group="Lid tilt")
    linear(pivot)
    return {"pot":pot,"pivot":pivot,"lid":lid,"knob":knob,"rim_z":h,"lift":lift,"beats":tuple(beats)}
