"""Synthetic moving point light with measured endpoint render comparison."""
import argparse
import json
from pathlib import Path
import sys
import tempfile

PREFIX="LIGHT_SWEEP_REPORT="
WIDTH,HEIGHT=96,64
TOL=1e-5


def args_for(argv):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--power",type=float,default=150)
    p.add_argument("--frames",type=int,default=49)
    a=p.parse_args(argv)
    if not 80<=a.power<=300 or not 25<=a.frames<=121:
        p.error("parameters outside supported bounds")
    return a


def position(frame,frames):
    t=(frame-1)/(frames-1)
    return -2+4*t*t*(3-2*t)


def create(bpy,a):
    if (not bpy.app.background or bpy.data.filepath or "--factory-startup" not in sys.argv
            or "--disable-autoexec" not in sys.argv):
        raise ValueError("fresh_factory_background_required")
    scene=bpy.data.scenes.new("SyntheticLightSweep")
    if bpy.context.window is not None:
        bpy.context.window.scene=scene
    scene.frame_start,scene.frame_end=1,a.frames
    scene.render.fps=24
    r=scene.render
    r.engine="CYCLES"
    scene.cycles.device="CPU"
    scene.cycles.samples=8
    scene.cycles.use_denoising=False
    r.threads_mode="FIXED"
    r.threads=2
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
    world.node_tree.nodes.get("Background").inputs["Color"].default_value=(0,0,0,1)
    scene.world=world
    mesh=bpy.data.meshes.new("DiffusePlaneMesh")
    mesh.from_pydata([(-3.2,-2.2,0),(3.2,-2.2,0),(3.2,2.2,0),(-3.2,2.2,0)],[],[(0,1,2,3)])
    mesh.update()
    plane=bpy.data.objects.new("DiffusePlane",mesh)
    scene.collection.objects.link(plane)
    mat=bpy.data.materials.new("NeutralDiffuse")
    mat.use_nodes=True
    nodes=mat.node_tree.nodes
    nodes.clear()
    diff=nodes.new("ShaderNodeBsdfDiffuse")
    diff.inputs["Color"].default_value=(.5,.5,.5,1)
    output=nodes.new("ShaderNodeOutputMaterial")
    mat.node_tree.links.new(diff.outputs["BSDF"],output.inputs["Surface"])
    plane.data.materials.append(mat)
    cd=bpy.data.cameras.new("FixedCameraData")
    cd.type="ORTHO"
    cd.ortho_scale=6
    cam=bpy.data.objects.new("FixedCamera",cd)
    scene.collection.objects.link(cam)
    cam.location=(0,0,6)
    scene.camera=cam
    ld=bpy.data.lights.new("MovingPoint","POINT")
    ld.energy=a.power
    ld.shadow_soft_size=.1
    light=bpy.data.objects.new("MovingPoint",ld)
    scene.collection.objects.link(light)
    light.location=(0,0,1.5)
    for frame in range(1,a.frames+1):
        light.location.x=position(frame,a.frames)
        light.keyframe_insert(data_path="location",index=0,frame=frame)
    for key in light.animation_data.action.fcurves[0].keyframe_points:
        key.interpolation="LINEAR"
    return scene,cam,light


def read_patches(bpy,path):
    image=bpy.data.images.load(str(path),check_existing=False)
    try:
        width,height=image.size
        if (width,height)!=(WIDTH,HEIGHT):
            raise RuntimeError("unexpected_render_dimensions")
        pixels=image.pixels[:]
        values=[]
        for center in (24,72):
            samples=[]
            for y in range(HEIGHT//2-2,HEIGHT//2+3):
                for x in range(center-2,center+3):
                    i=(y*width+x)*4
                    r,g,b=pixels[i:i+3]
                    samples.append(.2126*r+.7152*g+.0722*b)
            values.append(sum(samples)/len(samples))
        return values
    finally:
        bpy.data.images.remove(image)


def evaluate(bpy,scene,cam,light,a):
    scene.frame_set(1)
    reference=cam.matrix_world.copy()
    max_camera_error=max_position_error=0.
    for frame in range(1,a.frames+1):
        scene.frame_set(frame)
        dg=bpy.context.evaluated_depsgraph_get()
        cp=cam.evaluated_get(dg).matrix_world
        lp=light.evaluated_get(dg).matrix_world.translation
        max_camera_error=max(max_camera_error,*(abs(cp[i][j]-reference[i][j]) for i in range(4) for j in range(4)))
        max_position_error=max(max_position_error,abs(lp.x-position(frame,a.frames)),abs(lp.y),abs(lp.z-1.5))
    measures=[]
    with tempfile.TemporaryDirectory(prefix="light-sweep-") as folder:
        for frame in (1,a.frames):
            scene.frame_set(frame)
            path=Path(folder)/f"frame-{frame}.png"
            scene.render.filepath=str(path)
            bpy.ops.render.render(write_still=True,scene=scene.name)
            measures.append(read_patches(bpy,path))
    start,end=measures
    checks={"fixed_camera":max_camera_error<=TOL,"evaluated_light_motion":max_position_error<=TOL,
            "left_dominant_at_start":start[0]-start[1]>.04,
            "right_dominant_at_end":end[1]-end[0]>.04,
            "left_patch_dims":start[0]-end[0]>.04,"right_patch_brightens":end[1]-start[1]>.04}
    return {"checks_passed":all(checks.values()),"checks":checks,
            "frames":a.frames,"resolution":[WIDTH,HEIGHT],"cpu_threads":2,"samples":8,
            "start_left_right_luminance":start,"end_left_right_luminance":end,
            "left_change":end[0]-start[0],"right_change":end[1]-start[1],
            "max_camera_transform_error":max_camera_error,"max_light_position_error":max_position_error,
            "render_performed":True,"rendered_frame_count":2,"project_saved":False,
            "synthetic_scene_only":True,"manual_review_required":True}


def run():
    if "--" not in sys.argv:
        raise ValueError("expected_script_arguments")
    a=args_for(sys.argv[sys.argv.index("--")+1:])
    import bpy
    scene,cam,light=create(bpy,a)
    data=evaluate(bpy,scene,cam,light,a)
    print(PREFIX+json.dumps(data,sort_keys=True,allow_nan=False),flush=True)
    if not data["checks_passed"]:
        raise RuntimeError("light_sweep_check_failed")


if __name__=="__main__":
    run()
