"""Synthetic fixed key/fill setup with measured display-luma ratio."""
import argparse
import json
from pathlib import Path
import sys
import tempfile

PREFIX="LIGHT_CONTRAST_REPORT="
WIDTH,HEIGHT=96,64
KEY=160.
TOL=1e-4


def args_for(argv):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--frames",type=int,default=49)
    p.add_argument("--fill-low",type=float,default=20)
    p.add_argument("--fill-high",type=float,default=90)
    a=p.parse_args(argv)
    if not 25<=a.frames<=121 or not 10<=a.fill_low<=35 or not 70<=a.fill_high<=120:
        p.error("parameters outside supported bounds")
    return a


def fill_power(frame,a):
    t=(frame-1)/(a.frames-1)
    return a.fill_low+(a.fill_high-a.fill_low)*t*t*(3-2*t)


def create(bpy,a):
    if (not bpy.app.background or bpy.data.filepath or "--factory-startup" not in sys.argv
            or "--disable-autoexec" not in sys.argv):
        raise ValueError("fresh_factory_background_required")
    scene=bpy.data.scenes.new("SyntheticLightContrast")
    if bpy.context.window is not None:
        bpy.context.window.scene=scene
    scene.frame_start,scene.frame_end=1,a.frames
    scene.render.fps=24; scene.render.fps_base=1
    r=scene.render
    r.engine="CYCLES";scene.cycles.device="CPU";scene.cycles.samples=8;scene.cycles.use_denoising=False
    r.threads_mode="FIXED";r.threads=2
    r.resolution_x,r.resolution_y=WIDTH,HEIGHT;r.resolution_percentage=100
    r.image_settings.file_format="PNG";r.image_settings.color_mode="RGB";r.image_settings.color_depth="8"
    scene.view_settings.view_transform="Standard";scene.view_settings.exposure=0;scene.view_settings.gamma=1
    world=bpy.data.worlds.new("DarkWorld")
    world.use_nodes=True
    world.node_tree.nodes.get("Background").inputs["Color"].default_value=(.005,.005,.005,1)
    scene.world=world
    mesh=bpy.data.meshes.new("DiffuseFloorMesh")
    mesh.from_pydata([(-3.2,-2.2,0),(3.2,-2.2,0),(3.2,2.2,0),(-3.2,2.2,0)],[],[(0,1,2,3)])
    mesh.update()
    floor=bpy.data.objects.new("DiffuseFloor",mesh);scene.collection.objects.link(floor)
    mat=bpy.data.materials.new("NeutralDiffuse");mat.use_nodes=True
    n=mat.node_tree.nodes;n.clear();d=n.new("ShaderNodeBsdfDiffuse");d.inputs["Color"].default_value=(.5,.5,.5,1)
    o=n.new("ShaderNodeOutputMaterial");mat.node_tree.links.new(d.outputs["BSDF"],o.inputs["Surface"]);floor.data.materials.append(mat)
    cd=bpy.data.cameras.new("FixedCameraData");cd.type="ORTHO";cd.ortho_scale=6
    cam=bpy.data.objects.new("FixedCamera",cd);scene.collection.objects.link(cam);cam.location=(0,0,6);scene.camera=cam
    lights=[]
    for name,x,power in (("Key",-2,KEY),("Fill",2,a.fill_low)):
        ld=bpy.data.lights.new(name+"Data","POINT");ld.energy=power;ld.shadow_soft_size=.16
        light=bpy.data.objects.new(name,ld);scene.collection.objects.link(light);light.location=(x,0,1.5);lights.append(light)
    ld=lights[1].data
    for frame in range(1,a.frames+1):
        ld.energy=fill_power(frame,a);ld.keyframe_insert(data_path="energy",frame=frame)
    for key in ld.animation_data.action.fcurves[0].keyframe_points:
        key.interpolation="LINEAR"
    return scene,cam,lights


def read_patches(bpy,path):
    img=bpy.data.images.load(str(path),check_existing=False)
    try:
        w,h=img.size
        if (w,h)!=(WIDTH,HEIGHT):raise RuntimeError("unexpected_dimensions")
        pixels=img.pixels[:];means=[]
        for cx in (24,72):
            vals=[]
            for y in range(HEIGHT//2-3,HEIGHT//2+4):
                for x in range(cx-3,cx+4):
                    i=(y*w+x)*4;r,g,b=pixels[i:i+3];vals.append(.2126*r+.7152*g+.0722*b)
            means.append(sum(vals)/len(vals))
        return means
    finally:
        bpy.data.images.remove(img)


def evaluate(bpy,scene,cam,lights,a):
    scene.frame_set(1)
    refs=[o.matrix_world.copy() for o in [cam]+lights]
    max_transform_error=max_key_error=max_fill_error=0.
    values=[]
    for frame in range(1,a.frames+1):
        scene.frame_set(frame);dg=bpy.context.evaluated_depsgraph_get()
        for obj,ref in zip([cam]+lights,refs):
            m=obj.evaluated_get(dg).matrix_world
            max_transform_error=max(max_transform_error,*(abs(m[i][j]-ref[i][j]) for i in range(4) for j in range(4)))
        key=lights[0].evaluated_get(dg).data.energy
        fill=float(lights[1].evaluated_get(dg).data.energy)
        values.append(fill)
        max_key_error=max(max_key_error,abs(key-KEY));max_fill_error=max(max_fill_error,abs(fill-fill_power(frame,a)))
    patches=[]
    with tempfile.TemporaryDirectory(prefix="contrast-study-") as folder:
        for frame in (1,a.frames):
            scene.frame_set(frame);path=Path(folder)/f"frame-{frame}.png"
            scene.render.filepath=str(path);bpy.ops.render.render(write_still=True,scene=scene.name)
            patches.append(read_patches(bpy,path))
    if min(patches[0][1],patches[1][1])<=1e-6:
        raise RuntimeError("invalid_dark_patch_ratio")
    ratios=[row[0]/row[1] for row in patches]
    checks={"fixed_light_camera_transforms":max_transform_error<=TOL,"fixed_key_power":max_key_error<=TOL,
            "fill_profile":max_fill_error<=TOL,"fill_monotonic":all(y>=x-TOL for x,y in zip(values,values[1:])),
            "shade_patch_brightens":patches[1][1]-patches[0][1]>.03,
            "display_ratio_decreases":ratios[0]-ratios[1]>.1}
    return {"checks_passed":all(checks.values()),"checks":checks,"frames":a.frames,
            "fill_start_end":[values[0],values[-1]],"key_power":KEY,
            "start_key_shade_display_luma":patches[0],"end_key_shade_display_luma":patches[1],
            "start_end_display_ratio":ratios,"ratio_decrease":ratios[0]-ratios[1],
            "max_transform_error":max_transform_error,"max_key_error":max_key_error,"max_fill_error":max_fill_error,
            "resolution":[WIDTH,HEIGHT],"samples":8,"cpu_threads":2,"rendered_frame_count":2,
            "render_performed":True,"project_saved":False,"photometrically_calibrated":False,
            "aesthetic_quality_verified":False,"manual_review_required":True}


def run():
    if "--" not in sys.argv:raise ValueError("expected_script_arguments")
    a=args_for(sys.argv[sys.argv.index("--")+1:])
    import bpy
    scene,cam,lights=create(bpy,a)
    report=evaluate(bpy,scene,cam,lights,a)
    print(PREFIX+json.dumps(report,sort_keys=True,allow_nan=False),flush=True)
    if not report["checks_passed"]:raise RuntimeError("light_contrast_check_failed")


if __name__=="__main__":
    run()
