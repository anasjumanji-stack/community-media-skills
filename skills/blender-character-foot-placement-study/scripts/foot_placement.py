"""Original planar two-link geometric contact-blocking leg, not biomechanics."""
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
    p=m.node_tree.nodes.get("Principled BSDF");p.inputs["Base Color"].default_value=(*color,1);p.inputs["Roughness"].default_value=.72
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
def solve(y,z,L,scale):
    """Relative ankle coordinates in YZ; exact equal-link planar branch, reject singular/unreachable."""
    distance=math.hypot(y,z)
    if not .12*scale<=distance<=2*L-.015*scale:raise ValueError("Foot target outside safe authored geometric reach")
    theta=math.atan2(y,-z)
    half=math.acos(distance/(2*L))
    return theta-half,2*half
def linear(obj):
    action=obj.animation_data.action;curves=getattr(action,"fcurves",None)
    if curves is None:
        curves=[]
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:curves.extend(bag.fcurves)
    for curve in curves:
        for p in curve.keyframe_points:p.interpolation="LINEAR"
def create_foot_study(collection,*,name="FootStudy",scale=1.0,forward=.38,step_height=.12,lift=.13,
                      frame_start=1,frame_end=81):
    if not isinstance(collection,bpy.types.Collection) or collection.library is not None:raise ValueError("Explicit local collection required")
    if type(name) is not str or re.fullmatch(r"[A-Za-z0-9_-]{1,40}",name) is None:raise ValueError("Invalid name")
    s=num(scale,.4,2);forward=num(forward,.25,.68)*s;step=num(step_height,0,.24)*s;lift=num(lift,.06,.28)*s
    first=integer(frame_start,1,100000);last=integer(frame_end,1,100000)
    if not 36<=last-first<=240:raise ValueError("Invalid frame span")
    L=.42*s;H=.78*s;F=.055*s
    start=first+round((last-first)*.16);land=first+round((last-first)*.80)
    # Preflight the whole path before allocating any Blender data.
    plan={}
    for f in range(first,last+1):
        u=ease(max(0,min(1,(f-start)/(land-start))))
        y=-forward*u;z=step*u+4*lift*u*(1-u)
        a,b=solve(y,z+2*F-H,L,s)
        plan[f]={"target":(0,y,z),"hip":a,"knee":b,"ankle":-a-b}
    ids={k:f"{name}_{k}" for k in ("Pelvis","Body","Hip","Knee","Ankle","Thigh","Shin","Foot","Contact","PlatformA","PlatformB","MarkerA","MarkerB")}
    mids=[name+"_BodyMat",name+"_LegMat",name+"_StepMat"]
    if any(bpy.data.objects.get(x) or bpy.data.meshes.get(x) for x in ids.values()) or any(bpy.data.materials.get(x) for x in mids):raise ValueError("Existing data conflict")
    body=mat(mids[0],(.14,.34,.40));leg=mat(mids[1],(.29,.27,.22));step_mat=mat(mids[2],(.46,.36,.22))
    pelvis=empty(collection,ids["Pelvis"],loc=(0,0,H))
    ellipsoid(collection,ids["Body"],pelvis,(0,0,.18*s),(.21*s,.15*s,.26*s),body)
    hip=empty(collection,ids["Hip"],pelvis);knee=empty(collection,ids["Knee"],hip,(0,0,-L));ankle=empty(collection,ids["Ankle"],knee,(0,0,-L))
    ellipsoid(collection,ids["Thigh"],hip,(0,0,-L*.5),(.075*s,.074*s,L*.55),leg)
    ellipsoid(collection,ids["Shin"],knee,(0,0,-L*.5),(.066*s,.064*s,L*.55),leg)
    foot=ellipsoid(collection,ids["Foot"],ankle,(0,0,-F),(.085*s,.115*s,F),leg)
    contact=empty(collection,ids["Contact"],ankle,(0,0,-2*F))
    platforms=[];markers=[]
    for suffix,y,z in (("A",0,0),("B",-forward,step)):
        platforms.append(box(collection,ids["Platform"+suffix],None,(.15*s,.115*s,.055*s),(0,y,z-.055*s),step_mat))
        markers.append(empty(collection,ids["Marker"+suffix],loc=(0,y,z)))
    for f,row in plan.items():
        hip.rotation_euler=(row["hip"],0,0);knee.rotation_euler=(row["knee"],0,0);ankle.rotation_euler=(row["ankle"],0,0)
        for obj in (hip,knee,ankle):obj.keyframe_insert("rotation_euler",frame=f,group="Foot placement")
    for obj in (hip,knee,ankle):linear(obj)
    return {"pelvis":pelvis,"hip":hip,"knee":knee,"ankle":ankle,"foot":foot,"contact":contact,
            "platforms":tuple(platforms),"markers":tuple(markers),"plan":plan,"link_length":L,
            "frame_start":first,"frame_end":last,"leave":start,"land":land}
