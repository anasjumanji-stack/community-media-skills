#!/usr/bin/env python3
"""Original local synthetic reflection study; dielectric material, fixed geometry and camera."""
import argparse
import json
import math
import sys
from pathlib import Path

SCENE_NAME="Blender_Water_Reflection_Study"
MATERIAL_NAME="Synthetic_Reflection_Water"

def number(v,lo,hi,label):
    if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi:
        raise ValueError(f"{label} must be finite in {lo}..{hi}")
    return float(v)

def validate_settings(*,smooth=.055,rough=.42,ior=1.333,transmission=.65):
    smooth=number(smooth,.02,.25,"smooth roughness")
    rough=number(rough,.15,.60,"rough roughness")
    if rough-smooth<.10:raise ValueError("rough variant must exceed smooth roughness by at least .10")
    ior=number(ior,1.30,1.38,"dielectric IOR")
    transmission=number(transmission,.0,.85,"transmission weight")
    return dict(smooth=smooth,rough=rough,ior=ior,transmission=transmission)

def create_study(*,authorized=False,**overrides):
    import bpy
    from mathutils import Vector
    cfg=validate_settings(**overrides)
    if authorized is not True:raise ValueError("explicit fresh synthetic study authorization required")
    if not bpy.app.background or "--factory-startup" not in sys.argv or bpy.data.filepath:
        raise ValueError("requires unloaded background factory-startup session")
    if bpy.data.scenes.get(SCENE_NAME) is not None:raise ValueError("study scene already exists")
    if bpy.data.materials.get(MATERIAL_NAME) is not None:raise ValueError("study material already exists")
    scene=bpy.data.scenes.new(SCENE_NAME)
    scene.render.engine="CYCLES";scene.cycles.device="CPU";scene.cycles.samples=16
    scene.cycles.use_denoising=False;scene.cycles.seed=0
    scene.cycles.max_bounces=5;scene.cycles.glossy_bounces=3;scene.cycles.transmission_bounces=3;scene.cycles.diffuse_bounces=2
    scene.render.threads_mode="FIXED";scene.render.threads=2
    scene.render.resolution_x=160;scene.render.resolution_y=160;scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG";scene.render.image_settings.color_mode="RGB";scene.render.image_settings.compression=50
    scene.view_settings.view_transform="AgX"
    def material(name,col,roughness,emission=0):
        m=bpy.data.materials.new(name);m.use_nodes=True;m.diffuse_color=(*col,1)
        p=m.node_tree.nodes.get("Principled BSDF")
        p.inputs["Base Color"].default_value=(*col,1);p.inputs["Roughness"].default_value=roughness
        p.inputs["Metallic"].default_value=0
        if emission:
            p.inputs["Emission Color"].default_value=(*col,1);p.inputs["Emission Strength"].default_value=emission
        return m
    water=material(MATERIAL_NAME,(.12,.31,.35),cfg["smooth"])
    p=water.node_tree.nodes.get("Principled BSDF")
    p.inputs["IOR"].default_value=cfg["ior"];p.inputs["Transmission Weight"].default_value=cfg["transmission"]
    p.inputs["Specular IOR Level"].default_value=.5
    # Surface is an actual plane; no image-based or procedural fake reflection pattern.
    def mesh_object(name,v,f,m):
        mesh=bpy.data.meshes.new(name+"Geometry");mesh.from_pydata(v,[],f);mesh.update()
        o=bpy.data.objects.new(name,mesh);scene.collection.objects.link(o);mesh.materials.append(m);return o
    surface=mesh_object("Stationary_Water_Surface",[(-1.75,-1.70,0),(1.75,-1.70,0),(1.75,1.70,0),(-1.75,1.70,0)],[(0,1,2,3)],water)
    sub=material("Synthetic_Submerged_Base",(.045,.17,.18),.84)
    mesh_object("Stationary_Pond_Base",[(-1.77,-1.72,-.30),(1.77,-1.72,-.30),(1.77,1.72,-.30),(-1.77,1.72,-.30)],[(0,1,2,3)],sub)
    ground=material("Synthetic_Stationary_Bank",(.18,.122,.072),.78)
    def box(name,loc,size,m):
        x,y,z=size
        v=[(x*i,y*j,z*k) for i,j,k in [(-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)]]
        f=[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
        o=mesh_object(name,v,f,m);o.location=loc;return o
    # Thin stationary banks frame the water rather than occluding it.
    for x in [-1.85,1.85]:box("Stationary_Side_Bank",(x,0,-.14),(.10,1.88,.14),ground)
    box("Stationary_Rear_Bank",(0,1.88,-.14),(1.95,.18,.14),ground)
    box("Stationary_Front_Bank",(0,-1.80,-.14),(1.95,.10,.14),ground)
    # Two colored geometric subjects are actual 3D objects, not projected reflections.
    yellow=material("Synthetic_Golden_Subject",(.87,.47,.07),.34,.14)
    coral=material("Synthetic_Coral_Subject",(.70,.10,.055),.34,.13)
    ivory=material("Synthetic_Ivory_Subject",(.86,.86,.70),.36,.16)
    subjects=[
        box("Stationary_Golden_Column",(-.76,1.38,.47),(.20,.20,.47),yellow),
        box("Stationary_Coral_Column",(.07,1.42,.67),(.22,.19,.67),coral),
        box("Stationary_Ivory_Column",(.83,1.40,.38),(.24,.18,.38),ivory)]
    # One physically emitting panel is visible in reflected rays; other area lights provide illumination.
    panel=material("Synthetic_Reflection_Panel",(.95,.97,1.0),.28,3.0)
    panel_obj=box("Stationary_Emissive_Reflector",(-.10,1.56,1.56),(.76,.05,.105),panel)
    world=bpy.data.worlds.new("Synthetic_Reflection_World");world.use_nodes=True;scene.world=world
    bg=world.node_tree.nodes.get("Background");bg.inputs["Color"].default_value=(.37,.48,.65,1);bg.inputs["Strength"].default_value=.30
    for name,pos,power,color,size in [
        ("Warm_Key",(-3,-1,4),600,(1,.78,.55),3),
        ("Cool_Fill",(3,-1,4),260,(.72,.88,1),3),
        ("Strip_Reflection_Light",(0,2.3,3),380,(.89,.95,1),2)]:
        l=bpy.data.lights.new(name,"AREA");l.energy=power;l.color=color;l.shape="RECTANGLE";l.size=size;l.size_y=.65 if "Strip" in name else size
        o=bpy.data.objects.new(name,l);scene.collection.objects.link(o);o.location=pos
        o.rotation_euler=(Vector((0,0,.15))-o.location).to_track_quat("-Z","Y").to_euler()
    camd=bpy.data.cameras.new("Stationary_Reflection_Camera");camd.type="PERSP";camd.lens=38
    cam=bpy.data.objects.new("Stationary_Reflection_Camera",camd);scene.collection.objects.link(cam)
    cam.location=(.22,-4.6,1.9);cam.rotation_euler=(Vector((0,.20,.48))-cam.location).to_track_quat("-Z","Y").to_euler()
    scene.camera=cam
    return scene,water,surface,subjects+[panel_obj],cfg

def set_variant(scene,water,cfg,variant):
    """Change only material roughness in the explicitly created synthetic study."""
    import bpy
    if bpy.data.filepath or scene.name!=SCENE_NAME or bpy.data.scenes.get(SCENE_NAME)!=scene:
        raise ValueError("variant requires the fresh named synthetic study")
    if water.name!=MATERIAL_NAME or scene.objects.get("Stationary_Water_Surface") is None or scene.objects["Stationary_Water_Surface"].data.materials[0]!=water:
        raise ValueError("not the study water material")
    if variant not in ("smooth","rough"):raise ValueError("variant must be smooth or rough")
    validated=validate_settings(**cfg)
    water.node_tree.nodes.get("Principled BSDF").inputs["Roughness"].default_value=validated[variant]

def main(argv=None):
    import bpy
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--create-blank-study",required=True,action="store_true")
    p.add_argument("--smooth",type=float,default=.055);p.add_argument("--rough",type=float,default=.42)
    p.add_argument("--ior",type=float,default=1.333);p.add_argument("--transmission",type=float,default=.65)
    p.add_argument("--render-demo",action="store_true");p.add_argument("--output-dir",type=Path)
    a=p.parse_args(argv)
    if a.render_demo!=bool(a.output_dir):p.error("--render-demo requires explicit new --output-dir, and vice versa")
    if a.output_dir is not None and (a.output_dir.exists() or a.output_dir.is_symlink()):p.error("output directory already exists")
    scene,water,surface,subject,cfg=create_study(authorized=a.create_blank_study,smooth=a.smooth,rough=a.rough,ior=a.ior,transmission=a.transmission)
    report={"scene":scene.name,"smooth":cfg["smooth"],"rough":cfg["rough"],"study":"controlled synthetic flat dielectric reflection; not a fluid simulation"}
    if a.render_demo:
        a.output_dir.mkdir(parents=True,exist_ok=False)
        startup=bpy.context.window.scene
        try:
            bpy.context.window.scene=scene
            for variant in ("smooth","rough"):
                set_variant(scene,water,cfg,variant);bpy.context.view_layer.update()
                dest=a.output_dir/f"{variant}.png";scene.render.filepath=str(dest.resolve())
                bpy.ops.render.render(write_still=True,scene=scene.name)
                if not dest.is_file():raise RuntimeError("render not written")
        finally:
            set_variant(scene,water,cfg,"smooth")
            bpy.context.window.scene=startup
        report["rendered_variants"]=["smooth","rough"]
    print(json.dumps(report))
    return report
if __name__=="__main__":main(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
