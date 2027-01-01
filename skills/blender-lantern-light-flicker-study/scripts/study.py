"""Synthetic warm point-light modulation and tiny render comparison."""
import argparse
import json
import math
from pathlib import Path
import sys
import tempfile

PREFIX="LANTERN_FLICKER_REPORT="
WIDTH,HEIGHT=96,64
FPS=24
TOL=1e-4


def args_for(argv):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--power",type=float,default=120)
    p.add_argument("--fraction",type=float,default=.12)
    p.add_argument("--frequency",type=float,default=.6)
    p.add_argument("--frames",type=int,default=73)
    a=p.parse_args(argv)
    if not (80<=a.power<=220 and .05<=a.fraction<=.2 and .3<=a.frequency<=.8 and 49<=a.frames<=121):
        p.error("parameters outside supported bounds")
    return a


def energy(frame,a):
    t=(frame-1)/FPS
    phase=2*math.pi*a.frequency*t
    return a.power*(1+a.fraction*(.75*math.sin(phase)+.25*math.sin(2*phase+.4)))


def diffuse(bpy,name,color):
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    n=mat.node_tree.nodes
    n.clear()
    d=n.new("ShaderNodeBsdfDiffuse")
    d.inputs["Color"].default_value=(*color,1)
    o=n.new("ShaderNodeOutputMaterial")
    mat.node_tree.links.new(d.outputs["BSDF"],o.inputs["Surface"])
    return mat


def mesh_obj(bpy,scene,name,verts,faces,material):
    mesh=bpy.data.meshes.new(name+"Mesh")
    mesh.from_pydata(verts,[],faces)
    mesh.update()
    obj=bpy.data.objects.new(name,mesh)
    scene.collection.objects.link(obj)
    obj.data.materials.append(material)
    return obj


def create(bpy,a):
    if (not bpy.app.background or bpy.data.filepath or "--factory-startup" not in sys.argv
            or "--disable-autoexec" not in sys.argv):
        raise ValueError("fresh_factory_background_required")
    scene=bpy.data.scenes.new("SyntheticLanternFlicker")
    if bpy.context.window is not None:
        bpy.context.window.scene=scene
    scene.frame_start,scene.frame_end=1,a.frames
    scene.render.fps=FPS
    scene.render.fps_base=1
    r=scene.render
    r.engine="CYCLES"
    scene.cycles.device="CPU"
    scene.cycles.samples=8
    scene.cycles.use_denoising=False
    r.threads_mode="FIXED"; r.threads=2
    r.resolution_x,r.resolution_y=WIDTH,HEIGHT
    r.resolution_percentage=100
    r.image_settings.file_format="PNG"
    r.image_settings.color_mode="RGB"
    r.image_settings.color_depth="8"
    scene.view_settings.view_transform="Standard"
    scene.view_settings.exposure=0
    scene.view_settings.gamma=1
    world=bpy.data.worlds.new("DarkWorld")
    world.use_nodes=True
    world.node_tree.nodes.get("Background").inputs["Color"].default_value=(.005,.005,.005,1)
    scene.world=world
    mesh_obj(bpy,scene,"Floor",[(-3.2,-2.2,0),(3.2,-2.2,0),(3.2,2.2,0),(-3.2,2.2,0)],
             [(0,1,2,3)],diffuse(bpy,"FloorDiffuse",(.5,.5,.5)))
    # Decorative low ring, deliberately away from measured floor patch.
    ring_verts=[]; ring_faces=[]; segments=24
    for i in range(segments):
        t=2*math.pi*i/segments
        for radius,z in ((.21,.09),(.28,.09),(.21,.13),(.28,.13)):
            ring_verts.append((radius*math.cos(t),radius*math.sin(t),z))
    for i in range(segments):
        j=(i+1)%segments
        a0,b0=4*i,4*j
        ring_faces.extend([(a0,a0+1,b0+1,b0),(a0+2,b0+2,b0+3,a0+3),
                           (a0,b0,b0+2,a0+2),(a0+1,a0+3,b0+3,b0+1)])
    mesh_obj(bpy,scene,"LanternBaseRing",ring_verts,ring_faces,diffuse(bpy,"DarkMetal",(.14,.08,.04)))
    cd=bpy.data.cameras.new("FixedCameraData")
    cd.type="ORTHO"; cd.ortho_scale=6
    cam=bpy.data.objects.new("FixedCamera",cd)
    scene.collection.objects.link(cam); cam.location=(0,0,6); scene.camera=cam
    ld=bpy.data.lights.new("WarmPointData","POINT")
    ld.color=(1,.58,.25); ld.shadow_soft_size=.18
    light=bpy.data.objects.new("WarmPoint",ld)
    scene.collection.objects.link(light); light.location=(0,0,1.1)
    for frame in range(1,a.frames+1):
        ld.energy=energy(frame,a)
        ld.keyframe_insert(data_path="energy",frame=frame)
    for key in ld.animation_data.action.fcurves[0].keyframe_points:
        key.interpolation="LINEAR"
    return scene,cam,light


def read_patch(bpy,path):
    image=bpy.data.images.load(str(path),check_existing=False)
    try:
        w,h=image.size
        if (w,h)!=(WIDTH,HEIGHT):
            raise RuntimeError("unexpected_dimensions")
        pixels=image.pixels[:]; values=[]
        for y in range(HEIGHT//2-3,HEIGHT//2+4):
            for x in range(59,66):
                i=(y*w+x)*4
                r,g,b=pixels[i:i+3]
                values.append(.2126*r+.7152*g+.0722*b)
        return sum(values)/len(values)
    finally:
        bpy.data.images.remove(image)


def evaluate(bpy,scene,cam,light,a):
    scene.frame_set(1)
    refs=[cam.matrix_world.copy(),light.matrix_world.copy()]
    measured=[]; max_transform_error=max_power_error=0.
    for frame in range(1,a.frames+1):
        scene.frame_set(frame)
        dg=bpy.context.evaluated_depsgraph_get()
        for obj,ref in zip((cam,light),refs):
            matrix=obj.evaluated_get(dg).matrix_world
            max_transform_error=max(max_transform_error,*(abs(matrix[i][j]-ref[i][j]) for i in range(4) for j in range(4)))
        value=float(light.evaluated_get(dg).data.energy)
        measured.append(value)
        max_power_error=max(max_power_error,abs(value-energy(frame,a)))
    low_i=min(range(len(measured)),key=measured.__getitem__)
    high_i=max(range(len(measured)),key=measured.__getitem__)
    patch=[]
    with tempfile.TemporaryDirectory(prefix="lantern-study-") as folder:
        for frame in (low_i+1,high_i+1):
            scene.frame_set(frame)
            path=Path(folder)/f"frame-{frame}.png"
            scene.render.filepath=str(path)
            bpy.ops.render.render(write_still=True,scene=scene.name)
            patch.append(read_patch(bpy,path))
    checks={"fixed_camera_and_light":max_transform_error<=TOL,
            "power_readback":max_power_error<=TOL,
            "power_bounded":min(measured)>=a.power*(1-a.fraction)-TOL and max(measured)<=a.power*(1+a.fraction)+TOL,
            "power_actually_varies":max(measured)-min(measured)>.025*a.power,
            "measured_render_luminance_change":patch[1]-patch[0]>.005}
    return {"checks_passed":all(checks.values()),"checks":checks,"frames":a.frames,"fps":FPS,
            "power_min":measured[low_i],"power_max":measured[high_i],"min_power_frame":low_i+1,"max_power_frame":high_i+1,
            "declared_frequency_hz":a.frequency,"highest_authored_component_hz":2*a.frequency,
            "max_power_readback_error":max_power_error,"max_transform_error":max_transform_error,
            "low_high_patch_luminance":patch,"luminance_increase":patch[1]-patch[0],
            "rendered_frame_count":2,"resolution":[WIDTH,HEIGHT],"cpu_threads":2,"samples":8,
            "render_performed":True,"project_saved":False,"photosensitivity_safety_verified":False,
            "manual_review_required":True,"synthetic_scene_only":True}


def run():
    if "--" not in sys.argv:
        raise ValueError("expected_script_arguments")
    a=args_for(sys.argv[sys.argv.index("--")+1:])
    import bpy
    scene,cam,light=create(bpy,a)
    report=evaluate(bpy,scene,cam,light,a)
    print(PREFIX+json.dumps(report,sort_keys=True,allow_nan=False),flush=True)
    if not report["checks_passed"]:
        raise RuntimeError("lantern_flicker_check_failed")


if __name__=="__main__":
    run()
