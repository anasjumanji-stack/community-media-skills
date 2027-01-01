"""New synthetic sphere with explicit keyframed, contact-safe stylized bounce."""
import math
import re
import bpy

def number(v,lo,hi):
    if type(v) not in (int,float) or not lo<=v<=hi or not math.isfinite(v):raise ValueError("Invalid finite number")
    return float(v)

def integer(v,lo,hi):
    if type(v) is not int or not lo<=v<=hi:raise ValueError("Invalid integer")
    return v

def mat(name,color):
    m=bpy.data.materials.new(name);m.diffuse_color=(*color,1);m.use_nodes=True
    p=m.node_tree.nodes.get("Principled BSDF");p.inputs["Base Color"].default_value=(*color,1)
    p.inputs["Roughness"].default_value=.74;return m

def mesh(collection,name,verts,faces,material):
    data=bpy.data.meshes.new(name);data.from_pydata(verts,[],faces);data.update()
    obj=bpy.data.objects.new(name,data);collection.objects.link(obj);data.materials.append(material);return obj

def create_bounce_study(collection,*,name="BounceStudy",radius=.30,height=1.0,bounces=3,
                        decay=.58,frames_per_bounce=30,squash=.20,stretch=.12,frame_start=1,create_plane=True):
    if not isinstance(collection,bpy.types.Collection) or collection.library is not None:raise ValueError("Explicit local collection required")
    if type(name) is not str or re.fullmatch(r"[A-Za-z0-9_-]{1,40}",name) is None:raise ValueError("Invalid name")
    r=number(radius,.05,1.5);h=number(height,.05,4);n=integer(bounces,1,6);decay=number(decay,.20,.85)
    length=integer(frames_per_bounce,12,90);sq=number(squash,0,.30);st=number(stretch,0,.20)
    first=integer(frame_start,1,100000)
    if type(create_plane) is not bool:raise ValueError("Invalid plane option")
    intervals=[max(8,round(length*decay**(i/2))) for i in range(n)]
    contacts=[first]
    for duration in intervals:contacts.append(contacts[-1]+duration)
    if contacts[-1]>100000:raise ValueError("Timeline too long")
    ids=[name+"_Sphere",name+"_Plane"];mids=[name+"_PropSurface",name+"_FloorSurface"]
    if any(bpy.data.objects.get(x) or bpy.data.meshes.get(x) for x in ids) or any(bpy.data.materials.get(x) for x in mids):
        raise ValueError("Existing data conflict")
    rings=24;segments=40;verts=[(0,0,-r)];faces=[]
    for j in range(1,rings):
        phi=-math.pi/2+math.pi*j/rings
        for i in range(segments):
            a=2*math.pi*i/segments;verts.append((r*math.cos(phi)*math.cos(a),r*math.cos(phi)*math.sin(a),r*math.sin(phi)))
    top=len(verts);verts.append((0,0,r))
    for i in range(segments):
        ni=(i+1)%segments;faces.append((0,1+ni,1+i))
        for j in range(rings-2):
            q=1+j*segments+i;p=1+j*segments+ni;faces.append((q,p,p+segments,q+segments))
        start=1+(rings-2)*segments;faces.append((start+i,start+ni,top))
    obj=mesh(collection,ids[0],verts,faces,mat(mids[0],(.54,.25,.12)))
    for p in obj.data.polygons:p.use_smooth=True
    for i,duration in enumerate(intervals):
        for j in range(duration+1):
            t=j/duration
            clearance=4*(h*decay**i)*t*(1-t)
            # Equal compression at both contact endpoints, zero penetration even during linear interpolation.
            compression=sq*max(0,1-min(t,1-t)/.14)**2
            elongation=st*math.sin(math.pi*t)*abs(2*t-1)
            zscale=1-compression+elongation
            xy=1/math.sqrt(zscale)
            obj.scale=(xy,xy,zscale);obj.location=(0,0,r*zscale+clearance)
            obj.keyframe_insert("scale",frame=contacts[i]+j,group="Bounce shape")
            obj.keyframe_insert("location",frame=contacts[i]+j,group="Bounce contact")
    action=obj.animation_data.action;curves=getattr(action,"fcurves",None)
    if curves is None:
        curves=[]
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:curves.extend(bag.fcurves)
    for curve in curves:
        for point in curve.keyframe_points:point.interpolation="LINEAR"
    plane=None
    if create_plane:
        side=r*4+1
        plane=mesh(collection,ids[1],[(-side,-side,0),(side,-side,0),(side,side,0),(-side,side,0)],[(0,1,2,3)],mat(mids[1],(.19,.16,.13)))
    return {"sphere":obj,"plane":plane,"contacts":tuple(contacts),"radius":r,"height":h,"intervals":tuple(intervals)}
