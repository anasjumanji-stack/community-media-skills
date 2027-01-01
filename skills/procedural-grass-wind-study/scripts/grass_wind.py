"""Deterministic original Blender grass geometry and local wind keyframes."""
import math
import random
import re
import bpy

def finite(value, lo, hi, label):
    if type(value) not in (int, float) or not lo <= value <= hi or not math.isfinite(value):
        raise ValueError(f"{label}: invalid number")
    return float(value)

def integer(value, lo, hi, label):
    if type(value) is not int or not lo <= value <= hi:
        raise ValueError(f"{label}: invalid integer")
    return value

def create_grass_patch(collection, *, name="GrassWindPatch", seed=0, count=100,
                       width=3.0, depth=2.0, height=.35, wind_strength=.20,
                       wind_angle=30.0, cycles=1.0,
                       frame_start=1, frame_end=96, key_step=3):
    """Create only a new local patch object and its own data; never replace existing art."""
    if not isinstance(collection, bpy.types.Collection) or collection.library is not None:
        raise ValueError("Explicit local collection required")
    if type(name) is not str or re.fullmatch(r"[A-Za-z0-9_-]{1,48}", name) is None:
        raise ValueError("Invalid patch name")
    material_name = f"{name}_Surface"
    if bpy.data.objects.get(name) or bpy.data.meshes.get(name) or bpy.data.materials.get(material_name):
        raise ValueError("Patch or material name already exists")
    seed=integer(seed,0,65535,"seed"); count=integer(count,1,1600,"count")
    width=finite(width,.15,100,"width"); depth=finite(depth,.15,100,"depth")
    height=finite(height,.03,3,"height"); strength=finite(wind_strength,0,.55,"wind_strength")
    direction=math.radians(finite(wind_angle,-360,360,"wind_angle"))
    cycles=finite(cycles,.1,8,"cycles")
    first=integer(frame_start,1,100000,"frame_start"); last=integer(frame_end,1,100000,"frame_end")
    step=integer(key_step,1,20,"key_step")
    if not 1 <= last-first <= 600:
        raise ValueError("Animation span must be 1..600 frames")
    if (last-first)/cycles < max(4,step*4):
        raise ValueError("Wind animation is undersampled; choose smaller key_step, more frames or fewer cycles")
    rng=random.Random(seed)
    cols=max(1,min(count,math.ceil(math.sqrt(count*width/depth))))
    rows=math.ceil(count/cols)
    verts=[]; faces=[]; sine=[]; cosine=[]
    dx,dy=math.cos(direction),math.sin(direction)
    for i in range(count):
        col=i%cols; row=i//cols
        x=-width/2+(col+.5+rng.uniform(-.35,.35))*width/cols
        y=-depth/2+(row+.5+rng.uniform(-.35,.35))*depth/rows
        h=height*rng.uniform(.62,1.32)
        # A tapered curved blade with its own azimuth and static lean.
        az=rng.uniform(0,2*math.pi)
        ax,ay=math.cos(az),math.sin(az)
        bx,by=-ay,ax
        blade_width=min(h*rng.uniform(.065,.15), .36*min(width/cols,depth/rows))
        lean=h*rng.uniform(.07,.26); phase=rng.uniform(-.4,.4)+x*.75+y*.46
        flex=strength*h*rng.uniform(.72,1.0)
        start=len(verts)
        for level in range(5):
            t=level/4
            for side in (-1,1):
                taper=blade_width*(1-.94*t)**.8*.5
                # Keep even the two root-edge vertices fixed; t**2 is the displacement envelope.
                v=(x+ax*lean*t*t+side*bx*taper,
                   y+ay*lean*t*t+side*by*taper,
                   h*t*(1-.05*t))
                verts.append(v)
                a=flex*t*t
                # sin(omega t + phase) decomposition across two signed shape keys.
                # A slight transverse component produces nonuniform leaf sway.
                sine.append((v[0]+a*(dx*math.cos(phase)-.13*dy*math.sin(phase)),
                             v[1]+a*(dy*math.cos(phase)+.13*dx*math.sin(phase)),v[2]))
                cosine.append((v[0]+a*(dx*math.sin(phase)+.13*dy*math.cos(phase)),
                               v[1]+a*(dy*math.sin(phase)-.13*dx*math.cos(phase)),v[2]))
        for level in range(4):
            q=start+2*level
            faces.append((q,q+1,q+3,q+2))
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(verts,[],faces); mesh.update()
    obj=bpy.data.objects.new(name,mesh); collection.objects.link(obj)
    mat=bpy.data.materials.new(material_name); mat.diffuse_color=(.20,.38,.11,1); mat.use_nodes=True
    bsdf=mat.node_tree.nodes.get("Principled BSDF")
    if bsdf is None: raise RuntimeError("Principled material unavailable")
    bsdf.inputs["Base Color"].default_value=(.12,.29,.060,1)
    bsdf.inputs["Roughness"].default_value=.82
    bsdf.inputs["Metallic"].default_value=0
    mesh.materials.append(mat)
    obj.shape_key_add(name="Basis")
    k1=obj.shape_key_add(name="WindSin")
    k2=obj.shape_key_add(name="WindCos")
    for key,geometry in ((k1,sine),(k2,cosine)):
        key.slider_min=-1; key.slider_max=1
        for point,co in zip(key.data,geometry): point.co=co
    frames=list(range(first,last+1,step))
    if frames[-1]!=last: frames.append(last)
    for frame in frames:
        t=(frame-first)/(last-first)
        phase=2*math.pi*cycles*t
        k1.value=math.sin(phase); k2.value=math.cos(phase)
        k1.keyframe_insert("value",frame=frame,group="Grass wind weights")
        k2.keyframe_insert("value",frame=frame,group="Grass wind weights")
    # Blender 4.x exposes layered actions through channel bags; legacy actions through fcurves.
    action=mesh.shape_keys.animation_data.action
    curves=getattr(action,"fcurves",None)
    if curves is None:
        curves=[]
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    curves.extend(bag.fcurves)
    for fcurve in curves:
        for keyframe in fcurve.keyframe_points: keyframe.interpolation="LINEAR"
    return obj
