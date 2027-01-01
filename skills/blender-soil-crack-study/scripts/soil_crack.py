#!/usr/bin/env python3
"""Deterministic synthetic ground tile gap animation; not a physical fracture model."""
import argparse
import json
import math
import random
import sys
from pathlib import Path

SCENE_NAME="Blender_Soil_Crack_Study"

def _num(v,lo,hi,label):
    if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi:
        raise ValueError(f"{label} must be finite in {lo}..{hi}")
    return float(v)

def _int(v,lo,hi,label):
    if type(v) is not int or not lo<=v<=hi:
        raise ValueError(f"{label} must be integer in {lo}..{hi}")
    return v

def validate_settings(*,half_width=1.05,length=2.6,depth=.22,segments=16,jitter=.12,
                      gap=.24,frames=25,fps=12,seed=417):
    """Bound study dimensions and resolution before any Blender data creation."""
    half_width=_num(half_width,.75,1.6,"half_width")
    length=_num(length,1.4,3.0,"length")
    depth=_num(depth,.12,.35,"depth")
    segments=_int(segments,8,24,"segments")
    jitter=_num(jitter,.025,.18,"jitter")
    gap=_num(gap,.05,.32,"gap")
    frames=_int(frames,12,36,"frames")
    fps=_int(fps,8,24,"fps")
    seed=_int(seed,0,65535,"seed")
    return dict(half_width=half_width,length=length,depth=depth,segments=segments,
                jitter=jitter,gap=gap,frames=frames,fps=fps,seed=seed)

def seam_points(cfg):
    """Monotonic longitudinal coordinates; matching edges use identical points."""
    g=random.Random(cfg["seed"]);n=cfg["segments"];length=cfg["length"];j=cfg["jitter"]
    pts=[]
    for i in range(n+1):
        y=-length/2+length*i/n
        # Deterministic uneven seam within the narrow bounded strip.
        x=0.0 if i in (0,n) else j*(.56*math.sin(i*1.32)+.44*g.uniform(-1,1))
        pts.append((x,y,0.0))
    return pts

def gap_at(frame,cfg):
    if type(frame) is not int or not 1<=frame<=cfg["frames"]:
        raise ValueError("frame outside study")
    u=(frame-1)/(cfg["frames"]-1)
    return cfg["gap"]*u*u*(3-2*u)

def tile_mesh(cfg,side):
    """Closed prism with matching seam, actual geometry and inner vertical edge."""
    if side not in (-1,1):raise ValueError("side must be -1 or +1")
    pts=seam_points(cfg);outer=side*cfg["half_width"];depth=cfg["depth"]
    verts=[];faces=[]
    # row: outer top, seam top, outer bottom, seam bottom
    for x,y,z in pts:verts.extend([(outer,y,0),(x,y,0),(outer,y,-depth),(x,y,-depth)])
    for k in range(len(pts)-1):
        a=4*k;b=4*(k+1)
        faces.extend([(a,a+1,b+1,b),(a+2,b+2,b+3,a+3),
                      (a,b,b+2,a+2),(a+1,a+3,b+3,b+1)])
    a=4*(len(pts)-1)
    faces.extend([(0,2,3,1),(a,a+1,a+3,a+2)])
    # The right strip reverses winding for consistently outward top and inward seam normals.
    if side==1:faces=[tuple(reversed(x)) for x in faces]
    return verts,faces,[4*k+1 for k in range(len(pts))]

def create_study(*,authorized=False,**overrides):
    import bpy
    from mathutils import Vector
    cfg=validate_settings(**overrides)
    if authorized is not True:raise ValueError("explicit fresh synthetic study authorization required")
    if not bpy.app.background or "--factory-startup" not in sys.argv or bpy.data.filepath:
        raise ValueError("requires unloaded background factory-startup session")
    if bpy.data.scenes.get(SCENE_NAME) is not None:raise ValueError("study scene already exists")
    scene=bpy.data.scenes.new(SCENE_NAME)
    scene.frame_start=1;scene.frame_end=cfg["frames"];scene.render.fps=cfg["fps"]
    scene.render.engine="CYCLES";scene.cycles.device="CPU";scene.cycles.samples=8;scene.cycles.seed=0
    scene.cycles.use_denoising=False;scene.cycles.max_bounces=3
    scene.render.threads_mode="FIXED";scene.render.threads=2
    scene.render.resolution_x=128;scene.render.resolution_y=128;scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG";scene.render.image_settings.color_mode="RGB";scene.render.image_settings.compression=50
    scene.view_settings.view_transform="AgX"
    def material(name,colors,roughness=.82,bump_strength=.20):
        m=bpy.data.materials.new(name);m.use_nodes=True;m.diffuse_color=(*colors[1],1)
        nt=m.node_tree;bs=nt.nodes.get("Principled BSDF")
        bs.inputs["Roughness"].default_value=roughness
        coords=nt.nodes.new("ShaderNodeTexCoord");noise=nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value=11.5;noise.inputs["Detail"].default_value=3;noise.inputs["Roughness"].default_value=.72
        nt.links.new(coords.outputs["Generated"],noise.inputs["Vector"])
        ramp=nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position=.16;ramp.color_ramp.elements[0].color=(*colors[0],1)
        ramp.color_ramp.elements[1].position=.84;ramp.color_ramp.elements[1].color=(*colors[2],1)
        middle=ramp.color_ramp.elements.new(.48);middle.color=(*colors[1],1)
        nt.links.new(noise.outputs["Fac"],ramp.inputs[0]);nt.links.new(ramp.outputs[0],bs.inputs["Base Color"])
        bump=nt.nodes.new("ShaderNodeBump");bump.inputs["Strength"].default_value=bump_strength;bump.inputs["Distance"].default_value=.045
        nt.links.new(noise.outputs["Fac"],bump.inputs["Height"]);nt.links.new(bump.outputs[0],bs.inputs["Normal"])
        return m
    top=material("Synthetic_Original_Soil",((.12,.054,.020),(.28,.145,.057),(.48,.30,.12)),.86,.26)
    inner=material("Synthetic_Original_Inner_Soil",((.060,.028,.012),(.12,.057,.022),(.24,.12,.052)),.92,.25)
    bottom=material("Synthetic_Stationary_Subsoil",((.025,.017,.010),(.05,.034,.018),(.09,.06,.03)),.95,.14)
    def mesh_obj(name,verts,faces,mat):
        mesh=bpy.data.meshes.new(name+"Geometry");mesh.from_pydata(verts,[],faces);mesh.update()
        o=bpy.data.objects.new(name,mesh);scene.collection.objects.link(o);mesh.materials.append(mat)
        return o
    tiles={}
    for side,name in [(-1,"Left"),(1,"Right")]:
        v,f,indices=tile_mesh(cfg,side)
        o=mesh_obj(f"Study_{name}_Ground_Tile",v,f,top);o.data.materials.append(inner)
        for k,p in enumerate(o.data.polygons):
            p.material_index=0 if k<4*cfg["segments"] and k%4==0 else 1
        for frame in range(1,cfg["frames"]+1):
            o.location=(side*gap_at(frame,cfg)/2,0,0)
            o.keyframe_insert("location",frame=frame)
        action=o.animation_data.action
        if hasattr(action,"fcurves"):curves=action.fcurves
        else:curves=[f for layer in action.layers for strip in layer.strips for bag in strip.channelbags for f in bag.fcurves]
        for curve in curves:
            for k in curve.keyframe_points:k.interpolation="LINEAR"
        tiles[name]=dict(object=o,seam_indices=indices)
    # Fixed subsoil plane under the lifted strips; reveals the gap without inferring underground mechanisms.
    size=max(cfg["half_width"]+cfg["gap"],cfg["length"]/2)+.5;z=-cfg["depth"]-.02
    base=mesh_obj("Stationary_Subsoil_Plane",[(-size,-size,z),(size,-size,z),(size,size,z),(-size,size,z)],[(0,1,2,3)],bottom)
    world=bpy.data.worlds.new("Synthetic_Soil_World");world.use_nodes=True;scene.world=world
    bg=world.node_tree.nodes.get("Background");bg.inputs["Color"].default_value=(.47,.52,.60,1);bg.inputs["Strength"].default_value=.28
    for name,pos,power,color,size in [
        ("Warm_Grazing_Key",(-3,-1,4),690,(1,.77,.53),2.2),
        ("Cool_Shadow_Fill",(4,-2,4),180,(.72,.84,1),3.5),
        ("Surface_Rim",(1,3,4),360,(1,.87,.69),3)]:
        l=bpy.data.lights.new(name,"AREA");l.energy=power;l.color=color;l.shape="DISK";l.size=size
        lamp=bpy.data.objects.new(name,l);scene.collection.objects.link(lamp);lamp.location=pos
        lamp.rotation_euler=(-lamp.location).to_track_quat("-Z","Y").to_euler()
    camd=bpy.data.cameras.new("Stationary_Soil_Camera");camd.type="ORTHO"
    camd.ortho_scale=max(cfg["half_width"]*2+cfg["gap"],cfg["length"])*1.40
    cam=bpy.data.objects.new("Stationary_Soil_Camera",camd);scene.collection.objects.link(cam)
    cam.location=(2.0,-4.0,6.0);cam.rotation_euler=(-cam.location).to_track_quat("-Z","Y").to_euler()
    scene.camera=cam;scene.frame_set(1)
    return scene,tiles,cfg

def main(argv=None):
    import bpy
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--create-blank-study",required=True,action="store_true")
    p.add_argument("--half-width",type=float,default=1.05)
    p.add_argument("--length",type=float,default=2.6);p.add_argument("--depth",type=float,default=.22)
    p.add_argument("--segments",type=int,default=16);p.add_argument("--jitter",type=float,default=.12)
    p.add_argument("--gap",type=float,default=.24);p.add_argument("--frames",type=int,default=25)
    p.add_argument("--fps",type=int,default=12);p.add_argument("--seed",type=int,default=417)
    p.add_argument("--render-demo",action="store_true");p.add_argument("--output-dir",type=Path)
    a=p.parse_args(argv)
    if a.render_demo!=bool(a.output_dir):p.error("--render-demo requires explicit new --output-dir, and vice versa")
    if a.output_dir is not None and (a.output_dir.exists() or a.output_dir.is_symlink()):p.error("output directory already exists")
    opts=vars(a).copy()
    for key in ("create_blank_study","render_demo","output_dir"):opts.pop(key)
    scene,tiles,cfg=create_study(authorized=a.create_blank_study,**opts)
    report={"scene":scene.name,"frames":cfg["frames"],"gap":cfg["gap"],"study":"keyframed soil tile separation; not physical fracture"}
    if a.render_demo:
        a.output_dir.mkdir(parents=True,exist_ok=False)
        startup=bpy.context.window.scene
        try:
            bpy.context.window.scene=scene
            for n in (1,cfg["frames"]):
                scene.frame_set(n);bpy.context.view_layer.update()
                dst=a.output_dir/f"frame-{n:03d}.png";scene.render.filepath=str(dst.resolve())
                bpy.ops.render.render(write_still=True,scene=scene.name)
                if not dst.is_file():raise RuntimeError("render not written")
            report["rendered_frames"]=(1,cfg["frames"])
        finally:bpy.context.window.scene=startup
    print(json.dumps(report))
    return report
if __name__=="__main__":main(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
