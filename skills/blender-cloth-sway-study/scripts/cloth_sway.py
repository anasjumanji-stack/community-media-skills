"""Original procedural cloth-like shape-key study; not physical simulation."""
import math
import random
import re
import bpy

def bounded(value,lo,hi,label):
    if type(value) not in (int,float) or not lo<=value<=hi or not math.isfinite(value):
        raise ValueError(f"{label}: invalid finite number")
    return float(value)

def integer(value,lo,hi,label):
    if type(value) is not int or not lo<=value<=hi:
        raise ValueError(f"{label}: invalid integer")
    return value

def create_cloth_study(collection,*,name="FabricStudy",seed=0,width=2.4,height=1.2,
                       cols=32,rows=16,strength=.12,waves=1.4,cycles=1.5,
                       frame_start=1,frame_end=96,key_step=3):
    """Create new local strip geometry with a fixed left edge and motion shape keys."""
    if not isinstance(collection,bpy.types.Collection) or collection.library is not None:
        raise ValueError("Explicit local collection required")
    if type(name) is not str or re.fullmatch(r"[A-Za-z0-9_-]{1,48}",name) is None:
        raise ValueError("Invalid study name")
    mat_name=f"{name}_Surface"
    if bpy.data.objects.get(name) or bpy.data.meshes.get(name) or bpy.data.materials.get(mat_name):
        raise ValueError("Study name conflicts with existing data")
    seed=integer(seed,0,65535,"seed")
    width=bounded(width,.1,15,"width");height=bounded(height,.1,15,"height")
    cols=integer(cols,8,96,"cols");rows=integer(rows,4,64,"rows")
    strength=bounded(strength,0,.25,"strength");waves=bounded(waves,.25,3,"waves")
    cycles=bounded(cycles,.1,8,"cycles")
    first=integer(frame_start,1,100000,"frame_start");last=integer(frame_end,1,100000,"frame_end")
    step=integer(key_step,1,20,"key_step")
    if not 1<=last-first<=600:raise ValueError("Animation span must be 1..600")
    if cols/waves<8:raise ValueError("Wave geometry undersampled")
    if (last-first)/cycles<max(4,step*4):raise ValueError("Animation undersampled")
    rng=random.Random(seed);offset=rng.uniform(0,2*math.pi)
    verts=[];faces=[];sin_co=[];cos_co=[]
    for j in range(rows+1):
        v=j/rows
        for i in range(cols+1):
            u=i/cols
            x=width*u
            # Mild static curvature/droop; left edge is exactly straight and invariant.
            y=.025*width*u*u*math.sin(2*math.pi*v+offset)
            z=-height*v-.035*height*u*u
            p=(x,y,z);verts.append(p)
            phase=2*math.pi*(waves*u-.24*v)+offset
            amplitude=width*strength*u*u*(.82+.18*math.cos(math.pi*v))
            # sin(time + phase) decomposed into two signed motion keys.
            # A small vertical quadrature component suggests soft fold relief.
            sin_co.append((x,y+amplitude*math.cos(phase),z+.12*amplitude*math.sin(phase)))
            cos_co.append((x,y+amplitude*math.sin(phase),z-.12*amplitude*math.cos(phase)))
            if j<rows and i<cols:
                q=j*(cols+1)+i
                faces.append((q,q+1,q+cols+2,q+cols+1))
    mesh=bpy.data.meshes.new(name);mesh.from_pydata(verts,[],faces);mesh.update()
    obj=bpy.data.objects.new(name,mesh);collection.objects.link(obj)
    for poly in mesh.polygons:poly.use_smooth=True
    mat=bpy.data.materials.new(mat_name)
    shade=(.12+rng.uniform(-.017,.017),.30+rng.uniform(-.03,.03),.38+rng.uniform(-.035,.035))
    mat.diffuse_color=(*shade,1);mat.use_nodes=True
    shader=mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value=(*shade,1)
    shader.inputs["Metallic"].default_value=0
    shader.inputs["Roughness"].default_value=.85
    if shader.inputs.get("Sheen Weight") is not None:shader.inputs["Sheen Weight"].default_value=.15
    mesh.materials.append(mat)
    obj.shape_key_add(name="Basis")
    k1=obj.shape_key_add(name="SwaySin");k2=obj.shape_key_add(name="SwayCos")
    for key,co in ((k1,sin_co),(k2,cos_co)):
        key.slider_min=-1;key.slider_max=1
        for point,p in zip(key.data,co):point.co=p
    frames=list(range(first,last+1,step))
    if frames[-1]!=last:frames.append(last)
    for f in frames:
        theta=2*math.pi*cycles*(f-first)/(last-first)
        k1.value=math.sin(theta);k2.value=math.cos(theta)
        k1.keyframe_insert("value",frame=f,group="Cloth sway weights")
        k2.keyframe_insert("value",frame=f,group="Cloth sway weights")
    action=mesh.shape_keys.animation_data.action
    curves=getattr(action,"fcurves",None)
    if curves is None:
        curves=[]
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:curves.extend(bag.fcurves)
    for curve in curves:
        for point in curve.keyframe_points:point.interpolation="LINEAR"
    return obj
