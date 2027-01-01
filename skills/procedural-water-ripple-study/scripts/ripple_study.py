#!/usr/bin/env python3
"""Original bounded synthetic mesh-ripple animation for Blender; no external assets."""
import argparse
import json
import math
import sys
from pathlib import Path

SCENE_NAME = "Procedural_Water_Ripple_Study"

def _num(value, lo, hi, name):
    if type(value) not in (float, int) or not math.isfinite(value) or not lo <= value <= hi:
        raise ValueError(f"{name} must be a finite number in [{lo}, {hi}]")
    return float(value)

def _integer(value, lo, hi, name):
    if type(value) is not int or not lo <= value <= hi:
        raise ValueError(f"{name} must be an integer in [{lo}, {hi}]")
    return value

def validate_settings(*, radius=1.5, rings=22, segments=56, frames=25, fps=12,
                      amplitude=.075, wavelength=.40, speed=.72, decay=.65,
                      width=.32, source=(0.0, 0.0)):
    """Validate explicit bounded settings, excluding bool, NaN, and oversized studies."""
    radius = _num(radius, .8, 3, "radius")
    rings = _integer(rings, 12, 32, "rings")
    segments = _integer(segments, 24, 64, "segments")
    frames = _integer(frames, 8, 36, "frames")
    fps = _integer(fps, 8, 24, "fps")
    amplitude = _num(amplitude, .015, .15, "amplitude")
    wavelength = _num(wavelength, .20, 1.0, "wavelength")
    speed = _num(speed, .25, 1.8, "speed")
    decay = _num(decay, .15, 2.5, "decay")
    width = _num(width, .18, .60, "width")
    if not isinstance(source, (tuple, list)) or len(source) != 2:
        raise ValueError("source must contain two planar coordinates")
    source = tuple(_num(v, -radius*.5, radius*.5, "source coordinate") for v in source)
    if math.hypot(*source) > radius*.5:
        raise ValueError("source must lie within the inner half-radius")
    if radius / rings > wavelength / 3:
        raise ValueError("insufficient radial resolution for selected wavelength")
    if 2*math.pi*radius / segments > wavelength/2:
        raise ValueError("insufficient angular resolution for selected wavelength")
    return dict(radius=radius, rings=rings, segments=segments, frames=frames, fps=fps,
                amplitude=amplitude, wavelength=wavelength, speed=speed, decay=decay,
                width=width, source=source)

def height(x, y, time_s, settings):
    """A damped moving radial wave packet, fixed shore; illustrative, not fluid dynamics."""
    radius = settings["radius"]
    edge = math.hypot(x, y)
    if edge >= radius*(1-1e-10):
        return 0.0
    sx, sy = settings["source"]
    d = math.hypot(x-sx, y-sy)
    front = settings["speed"]*time_s
    phase = d-front
    envelope = math.exp(-.5*(phase/settings["width"])**2)
    # Smooth falloff in the outer 20% so shore remains stationary, without a sharp seam.
    u = max(0.0, min(1.0, (radius-edge)/(radius*.20)))
    shore = u*u*(3-2*u)
    return (settings["amplitude"] * math.exp(-settings["decay"]*time_s)
            * envelope * math.cos(2*math.pi*phase/settings["wavelength"]) * shore)

def mesh_topology(settings):
    """Return deterministic centered disk with triangular center and annular quads."""
    radius, rings, segments = (settings[k] for k in ("radius", "rings", "segments"))
    verts = [(0.0,0.0,0.0)]
    for k in range(1, rings+1):
        r = radius*k/rings
        for j in range(segments):
            a = 2*math.pi*j/segments
            verts.append((r*math.cos(a),r*math.sin(a),0.0))
    faces = [(0,1+j,1+(j+1)%segments) for j in range(segments)]
    for k in range(rings-1):
        start = 1+k*segments
        for j in range(segments):
            j2 = (j+1)%segments
            faces.append((start+j,start+segments+j,start+segments+j2,start+j2))
    return verts,faces

def sample_displacement(settings, f):
    if type(f) is not int or not 1 <= f <= settings["frames"]:
        raise ValueError("frame outside study")
    verts,_ = mesh_topology(settings)
    t=(f-1)/settings["fps"]
    return [height(x,y,t,settings) for x,y,_ in verts]

def create_study(*, authorized=False, **overrides):
    """Create a new scene in an unloaded factory-startup background session only."""
    import bpy
    from mathutils import Vector
    cfg = validate_settings(**overrides)
    if authorized is not True:
        raise ValueError("explicit synthetic study authorization required")
    if not bpy.app.background or "--factory-startup" not in sys.argv or bpy.data.filepath:
        raise ValueError("requires fresh background --factory-startup; no loaded project")
    if any(s.name == SCENE_NAME for s in bpy.data.scenes):
        raise ValueError("synthetic scene already exists")
    scene = bpy.data.scenes.new(SCENE_NAME)
    scene.frame_start=1; scene.frame_end=cfg["frames"]; scene.render.fps=cfg["fps"]
    scene.render.engine="CYCLES"
    scene.cycles.device="CPU"; scene.cycles.samples=8
    scene.cycles.seed=0; scene.cycles.use_denoising=False
    scene.cycles.max_bounces=3; scene.cycles.diffuse_bounces=1; scene.cycles.glossy_bounces=2
    scene.render.threads_mode="FIXED"; scene.render.threads=2
    scene.render.resolution_x=128; scene.render.resolution_y=128
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG"; scene.render.image_settings.color_mode="RGB"
    scene.render.image_settings.compression=50
    scene.view_settings.view_transform="AgX"
    def object_from_mesh(name, verts, faces, material=None):
        mesh=bpy.data.meshes.new(name+"Geometry")
        mesh.from_pydata(verts,[],faces); mesh.update()
        obj=bpy.data.objects.new(name,mesh)
        scene.collection.objects.link(obj)
        if material: mesh.materials.append(material)
        return obj
    def material(name, color, roughness, metal=0):
        m=bpy.data.materials.new(name); m.use_nodes=True
        b=m.node_tree.nodes.get("Principled BSDF")
        b.inputs["Base Color"].default_value=(*color,1)
        b.inputs["Roughness"].default_value=roughness
        b.inputs["Metallic"].default_value=metal
        m.diffuse_color=(*color,1)
        return m
    verts,faces=mesh_topology(cfg)
    pond=object_from_mesh("Synthetic_Ripple_Surface",verts,faces,
                          material("Synthetic_Local_Water",(.055,.20,.27),.17,.17))
    for p in pond.data.polygons:p.use_smooth=True
    # Each actual mesh shape is baked from the same analytical equation at the integer frame.
    # Between adjacent frames default linear key interpolation blends the adjacent shapes.
    basis=pond.shape_key_add(name="Stationary_Surface")
    for frame in range(1,cfg["frames"]+1):
        key=pond.shape_key_add(name=f"Ripple_{frame:03d}")
        z=sample_displacement(cfg,frame)
        for i,v in enumerate(key.data):v.co.z=z[i]
        if frame>1:key.value=0;key.keyframe_insert("value",frame=frame-1)
        key.value=1;key.keyframe_insert("value",frame=frame)
        if frame<cfg["frames"]:key.value=0;key.keyframe_insert("value",frame=frame+1)
    action=pond.data.shape_keys.animation_data.action
    # Blender 4.4+ layered actions expose a channelbag; older Blender exposes fcurves.
    if hasattr(action,"fcurves"):
        curves=action.fcurves
    else:
        curves=[]
        for layer in action.layers:
            for strip in layer.strips:
                for channelbag in strip.channelbags:
                    curves.extend(channelbag.fcurves)
    for curve in curves:
        for kp in curve.keyframe_points:kp.interpolation="LINEAR"
    # Actual stationary annular bank; interior edge remains at z=0.  No externally supplied texture.
    r=cfg["radius"]; n=cfg["segments"]
    bankverts=[]
    for rad,z in [(r,0),(r+.20,.04),(r+.53,-.07),(r+.55,-.24)]:
        for j in range(n):
            a=2*math.pi*j/n; bankverts.append((rad*math.cos(a),rad*math.sin(a),z))
    bankfaces=[]
    for k in range(3):
        for j in range(n): bankfaces.append((k*n+j,(k+1)*n+j,(k+1)*n+(j+1)%n,k*n+(j+1)%n))
    bank=object_from_mesh("Stationary_Sculpted_Bank",bankverts,bankfaces,
                         material("Synthetic_Bank_Matte",(.20,.145,.090),.76))
    for p in bank.data.polygons:p.use_smooth=True
    size=r+1.3
    floor=object_from_mesh("Stationary_Floor",[(-size,-size,-.26),(size,-size,-.26),(size,size,-.26),(-size,size,-.26)],[(0,1,2,3)],material("Synthetic_Floor_Matte",(.09,.11,.09),.83))
    world=bpy.data.worlds.new("Synthetic_Ripple_World");world.use_nodes=True
    bg=world.node_tree.nodes.get("Background"); bg.inputs["Color"].default_value=(.32,.42,.58,1);bg.inputs["Strength"].default_value=.32
    scene.world=world
    for name,pos,power,color,size in [
        ("Warm_Key",(-3,-2,5),560,(1,.78,.54),3),
        ("Cool_Fill",(3,-1,4),240,(.68,.84,1),2),
        ("Water_Reflection",(1,3,4),480,(.8,.94,1),2.3)]:
        l=bpy.data.lights.new(name,"AREA");l.energy=power;l.color=color;l.shape="DISK";l.size=size
        o=bpy.data.objects.new(name,l);scene.collection.objects.link(o);o.location=pos
        o.rotation_euler=(Vector((0,0,0))-o.location).to_track_quat("-Z","Y").to_euler()
    camera_data=bpy.data.cameras.new("Stationary_Study_Camera");camera_data.type="ORTHO";camera_data.ortho_scale=2.65*(r+.48)
    camera=bpy.data.objects.new("Stationary_Study_Camera",camera_data);scene.collection.objects.link(camera)
    camera.location=(r*2.4,-r*2.9,r*2.4);camera.rotation_euler=(-camera.location).to_track_quat("-Z","Y").to_euler()
    scene.camera=camera
    scene.frame_set(1)
    return scene,pond,cfg

def main(argv=None):
    import bpy
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--create-blank-study",action="store_true",required=True)
    p.add_argument("--radius",type=float,default=1.5)
    p.add_argument("--rings",type=int,default=22);p.add_argument("--segments",type=int,default=56)
    p.add_argument("--frames",type=int,default=25);p.add_argument("--fps",type=int,default=12)
    p.add_argument("--amplitude",type=float,default=.075);p.add_argument("--wavelength",type=float,default=.4)
    p.add_argument("--speed",type=float,default=.72);p.add_argument("--decay",type=float,default=.65)
    p.add_argument("--width",type=float,default=.32);p.add_argument("--source",type=float,nargs=2,default=(0.,0.))
    p.add_argument("--render-demo",action="store_true");p.add_argument("--output-dir",type=Path)
    a=p.parse_args(argv)
    if a.render_demo != bool(a.output_dir):p.error("--render-demo requires explicit new --output-dir, and vice versa")
    if a.output_dir is not None and a.output_dir.exists():p.error("output directory already exists")
    opts=vars(a).copy()
    for k in ("render_demo","output_dir","create_blank_study"):opts.pop(k)
    scene,pond,cfg=create_study(authorized=a.create_blank_study,**opts)
    result={"scene":scene.name,"frames":cfg["frames"],"vertices":len(pond.data.vertices),
            "study":"kinematic mesh displacement, not a numerical fluid simulation"}
    if a.render_demo:
        a.output_dir.mkdir(parents=True,exist_ok=False)
        startup=bpy.context.window.scene
        try:
            bpy.context.window.scene=scene
            for n in (1, min(cfg["frames"],1+cfg["fps"])):
                scene.frame_set(n)
                bpy.context.view_layer.update()
                pth=a.output_dir/f"frame-{n:03d}.png"
                scene.render.filepath=str(pth.resolve())
                bpy.ops.render.render(write_still=True,scene=scene.name)
                if not pth.is_file():raise RuntimeError("render not written")
        finally:
            bpy.context.window.scene=startup
        result["output_dir"]=str(a.output_dir)
    print(json.dumps(result,ensure_ascii=False))
    return result

if __name__=="__main__":
    main(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
