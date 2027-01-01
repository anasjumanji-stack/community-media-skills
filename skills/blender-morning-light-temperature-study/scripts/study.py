"""Fresh synthetic warm-to-cool RGB light transition and tiny render check."""
import argparse
import json
from pathlib import Path
import sys
import tempfile

PREFIX="MORNING_LIGHT_REPORT="
WIDTH,HEIGHT=96,64
WARM=(1.,.52,.22)
COOL=(.68,.83,1.)
TOL=1e-4


def args_for(argv):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--frames",type=int,default=49)
    p.add_argument("--power",type=float,default=140)
    a=p.parse_args(argv)
    if not 25<=a.frames<=121 or not 80<=a.power<=220:
        p.error("parameters outside supported bounds")
    return a


def color(frame,frames):
    t=(frame-1)/(frames-1)
    u=t*t*(3-2*t)
    return tuple(a+(b-a)*u for a,b in zip(WARM,COOL))


def create(bpy,a):
    if (not bpy.app.background or bpy.data.filepath or "--factory-startup" not in sys.argv
            or "--disable-autoexec" not in sys.argv):
        raise ValueError("fresh_factory_background_required")
    scene=bpy.data.scenes.new("SyntheticMorningLight")
    if bpy.context.window is not None:
        bpy.context.window.scene=scene
    scene.frame_start,scene.frame_end=1,a.frames
    scene.render.fps=24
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
    mesh=bpy.data.meshes.new("FloorMesh")
    mesh.from_pydata([(-3.2,-2.2,0),(3.2,-2.2,0),(3.2,2.2,0),(-3.2,2.2,0)],[],[(0,1,2,3)])
    mesh.update()
    plane=bpy.data.objects.new("NeutralFloor",mesh)
    scene.collection.objects.link(plane)
    mat=bpy.data.materials.new("NeutralDiffuse")
    mat.use_nodes=True
    nodes=mat.node_tree.nodes
    nodes.clear()
    d=nodes.new("ShaderNodeBsdfDiffuse")
    d.inputs["Color"].default_value=(.5,.5,.5,1)
    o=nodes.new("ShaderNodeOutputMaterial")
    mat.node_tree.links.new(d.outputs["BSDF"],o.inputs["Surface"])
    plane.data.materials.append(mat)
    cd=bpy.data.cameras.new("FixedCameraData")
    cd.type="ORTHO"; cd.ortho_scale=6
    cam=bpy.data.objects.new("FixedCamera",cd)
    scene.collection.objects.link(cam); cam.location=(0,0,6); scene.camera=cam
    ld=bpy.data.lights.new("MorningLightData","POINT")
    ld.energy=a.power; ld.shadow_soft_size=.3
    light=bpy.data.objects.new("MorningLight",ld)
    scene.collection.objects.link(light); light.location=(0,0,1.7)
    for frame in range(1,a.frames+1):
        ld.color=color(frame,a.frames)
        ld.keyframe_insert(data_path="color",frame=frame)
    for curve in ld.animation_data.action.fcurves:
        for key in curve.keyframe_points:
            key.interpolation="LINEAR"
    return scene,cam,light


def read_patch(bpy,path):
    image=bpy.data.images.load(str(path),check_existing=False)
    try:
        w,h=image.size
        if (w,h)!=(WIDTH,HEIGHT):
            raise RuntimeError("unexpected_dimensions")
        pixels=image.pixels[:]; sums=[0.,0.,0.]
        for y in range(HEIGHT//2-3,HEIGHT//2+4):
            for x in range(WIDTH//2-3,WIDTH//2+4):
                i=(y*w+x)*4
                for j in range(3):
                    sums[j]+=pixels[i+j]
        return [x/49 for x in sums]
    finally:
        bpy.data.images.remove(image)


def evaluate(bpy,scene,cam,light,a):
    scene.frame_set(1)
    refs=[cam.matrix_world.copy(),light.matrix_world.copy()]
    max_transform_error=max_color_error=max_power_error=0.
    colors=[]
    for frame in range(1,a.frames+1):
        scene.frame_set(frame)
        dg=bpy.context.evaluated_depsgraph_get()
        for obj,ref in zip((cam,light),refs):
            m=obj.evaluated_get(dg).matrix_world
            max_transform_error=max(max_transform_error,*(abs(m[i][j]-ref[i][j]) for i in range(4) for j in range(4)))
        data=light.evaluated_get(dg).data
        value=tuple(float(x) for x in data.color)
        colors.append(value)
        max_color_error=max(max_color_error,*(abs(x-y) for x,y in zip(value,color(frame,a.frames))))
        max_power_error=max(max_power_error,abs(data.energy-a.power))
    patch=[]
    with tempfile.TemporaryDirectory(prefix="morning-light-") as folder:
        for frame in (1,a.frames):
            scene.frame_set(frame)
            path=Path(folder)/f"frame-{frame}.png"
            scene.render.filepath=str(path)
            bpy.ops.render.render(write_still=True,scene=scene.name)
            patch.append(read_patch(bpy,path))
    warm_balance=patch[0][0]-patch[0][2]
    cool_balance=patch[1][0]-patch[1][2]
    checks={"fixed_camera_and_light":max_transform_error<=TOL,"constant_power":max_power_error<=TOL,
            "color_readback":max_color_error<=TOL,
            "red_decreases":all(y[0]<=x[0]+TOL for x,y in zip(colors,colors[1:])),
            "blue_increases":all(y[2]>=x[2]-TOL for x,y in zip(colors,colors[1:])),
            "render_warm_to_cool_balance":warm_balance>.04 and cool_balance<-.02 and warm_balance-cool_balance>.08}
    return {"checks_passed":all(checks.values()),"checks":checks,"frames":a.frames,
            "start_light_rgb":colors[0],"end_light_rgb":colors[-1],"max_color_error":max_color_error,
            "max_power_error":max_power_error,"max_transform_error":max_transform_error,
            "start_render_patch_rgb":patch[0],"end_render_patch_rgb":patch[1],
            "start_red_minus_blue":warm_balance,"end_red_minus_blue":cool_balance,
            "red_blue_balance_change":cool_balance-warm_balance,
            "color_temperature_calibrated":False,"render_performed":True,"rendered_frame_count":2,
            "resolution":[WIDTH,HEIGHT],"cpu_threads":2,"samples":8,"project_saved":False,
            "synthetic_scene_only":True,"manual_review_required":True}


def run():
    if "--" not in sys.argv:
        raise ValueError("expected_script_arguments")
    a=args_for(sys.argv[sys.argv.index("--")+1:])
    import bpy
    scene,cam,light=create(bpy,a)
    report=evaluate(bpy,scene,cam,light,a)
    print(PREFIX+json.dumps(report,sort_keys=True,allow_nan=False),flush=True)
    if not report["checks_passed"]:
        raise RuntimeError("morning_light_check_failed")


if __name__=="__main__":
    run()
