"""Tiny synthetic Blender render with compositor color-grade comparison."""
import argparse
import json
import math
from pathlib import Path
import sys
import tempfile

PREFIX="COMPOSITOR_GRADE_REPORT="
WIDTH,HEIGHT=96,64
COLORS=((.08,.08,.08),(.55,.55,.55),(.5,.12,.07),(.08,.35,.5))
CENTERS=((24,16),(72,16),(24,48),(72,48))


def arguments(argv):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exposure",type=float,default=.5)
    parser.add_argument("--contrast",type=float,default=10)
    parser.add_argument("--saturation",type=float,default=.75)
    args=parser.parse_args(argv)
    if (not math.isfinite(args.exposure) or not -2<=args.exposure<=2 or
            not math.isfinite(args.contrast) or not -30<=args.contrast<=30 or
            not math.isfinite(args.saturation) or not 0<=args.saturation<=2):
        parser.error("grade values outside supported bounds")
    return args


def create_scene(bpy):
    if (not bpy.app.background or bpy.data.filepath or
            "--factory-startup" not in sys.argv or "--disable-autoexec" not in sys.argv):
        raise ValueError("requires_background_factory_startup_disable_autoexec_no_project")
    scene=bpy.data.scenes.new("SyntheticGradeStudy")
    if bpy.context.window is not None:
        bpy.context.window.scene=scene
    render=scene.render
    render.engine="CYCLES"
    scene.cycles.device="CPU"
    scene.cycles.samples=4
    scene.cycles.use_denoising=False
    render.threads_mode="FIXED"
    render.threads=2
    render.resolution_x,render.resolution_y=WIDTH,HEIGHT
    render.resolution_percentage=100
    render.image_settings.file_format="PNG"
    render.image_settings.color_mode="RGB"
    render.image_settings.color_depth="8"
    scene.view_settings.view_transform="Standard"
    scene.view_settings.exposure=0
    scene.view_settings.gamma=1
    camera_data=bpy.data.cameras.new("StudyCamera")
    camera_data.type="ORTHO"
    camera_data.ortho_scale=6
    camera=bpy.data.objects.new("StudyCamera",camera_data)
    scene.collection.objects.link(camera)
    camera.rotation_euler=(math.pi/2,0,0)
    scene.camera=camera
    world=bpy.data.worlds.new("StudyWorld")
    world.use_nodes=True
    world.node_tree.nodes.get("Background").inputs["Color"].default_value=(0,0,0,1)
    scene.world=world
    for i,((x,z),color) in enumerate(zip(((-1.5,-1),(1.5,-1),(-1.5,1),(1.5,1)),COLORS),1):
        mesh=bpy.data.meshes.new(f"SwatchMesh{i}")
        mesh.from_pydata([(-1.2,0,-.75),(1.2,0,-.75),(1.2,0,.75),(-1.2,0,.75)],[],[(0,1,2,3)])
        mesh.update()
        obj=bpy.data.objects.new(f"Swatch{i}",mesh)
        scene.collection.objects.link(obj)
        obj.location=(x,4,z)
        mat=bpy.data.materials.new(f"SwatchMaterial{i}")
        mat.use_nodes=True
        nodes=mat.node_tree.nodes
        nodes.clear()
        emission=nodes.new("ShaderNodeEmission")
        emission.inputs["Color"].default_value=(*color,1)
        emission.inputs["Strength"].default_value=1
        output=nodes.new("ShaderNodeOutputMaterial")
        mat.node_tree.links.new(emission.outputs["Emission"],output.inputs["Surface"])
        obj.data.materials.append(mat)
    scene.use_nodes=False
    return scene


def grade_nodes(scene,args):
    scene.use_nodes=True
    tree=scene.node_tree
    tree.nodes.clear()
    layers=tree.nodes.new("CompositorNodeRLayers")
    layers.scene=scene
    exposure=tree.nodes.new("CompositorNodeExposure")
    exposure.inputs["Exposure"].default_value=args.exposure
    contrast=tree.nodes.new("CompositorNodeBrightContrast")
    contrast.inputs["Bright"].default_value=0
    contrast.inputs["Contrast"].default_value=args.contrast
    saturation=tree.nodes.new("CompositorNodeHueSat")
    saturation.inputs["Hue"].default_value=.5
    saturation.inputs["Saturation"].default_value=args.saturation
    saturation.inputs["Value"].default_value=1
    saturation.inputs["Fac"].default_value=1
    output=tree.nodes.new("CompositorNodeComposite")
    tree.links.new(layers.outputs["Image"],exposure.inputs["Image"])
    tree.links.new(exposure.outputs["Image"],contrast.inputs["Image"])
    tree.links.new(contrast.outputs["Image"],saturation.inputs["Image"])
    tree.links.new(saturation.outputs["Image"],output.inputs["Image"])
    return {"exposure":float(exposure.inputs["Exposure"].default_value),
            "contrast":float(contrast.inputs["Contrast"].default_value),
            "saturation":float(saturation.inputs["Saturation"].default_value)}


def read_swatches(bpy,path):
    image=bpy.data.images.load(str(path),check_existing=False)
    try:
        width,height=image.size
        if (width,height)!=(WIDTH,HEIGHT):
            raise RuntimeError("unexpected_render_dimensions")
        pixels=image.pixels[:]
        samples=[]
        for cx,cy in CENTERS:
            sums=[0.,0.,0.]
            for y in range(cy-2,cy+3):
                for x in range(cx-2,cx+3):
                    i=(y*width+x)*4
                    for c in range(3):
                        sums[c]+=pixels[i+c]
            samples.append([v/25 for v in sums])
        return samples
    finally:
        bpy.data.images.remove(image)


def render_comparison(bpy,scene,args):
    with tempfile.TemporaryDirectory(prefix="compositor-study-") as folder:
        baseline_path=Path(folder)/"baseline.png"
        scene.render.filepath=str(baseline_path)
        bpy.ops.render.render(write_still=True,scene=scene.name)
        baseline=read_swatches(bpy,baseline_path)
        actual=grade_nodes(scene,args)
        candidate_path=Path(folder)/"candidate.png"
        scene.render.filepath=str(candidate_path)
        bpy.ops.render.render(write_still=True,scene=scene.name)
        candidate=read_swatches(bpy,candidate_path)
    return baseline,candidate,actual


def metrics(rgb):
    r,g,b=rgb
    return {"rgb":rgb,"luminance_estimate":.2126*r+.7152*g+.0722*b,
            "chroma_range":max(rgb)-min(rgb),"channel_near_white":any(x>=.99 for x in rgb),
            "channel_near_black":any(x<=.01 for x in rgb)}


def report(baseline,candidate,actual,args):
    expected={"exposure":args.exposure,"contrast":args.contrast,"saturation":args.saturation}
    readback=all(abs(actual[k]-v)<=1e-5 for k,v in expected.items())
    differences=[]
    for a,b in zip(baseline,candidate):
        ma,mb=metrics(a),metrics(b)
        differences.append({"baseline":ma,"graded":mb,
                            "luminance_change":mb["luminance_estimate"]-ma["luminance_estimate"],
                            "chroma_range_change":mb["chroma_range"]-ma["chroma_range"]})
    mean_abs=sum(abs(a-b) for old,new in zip(baseline,candidate) for a,b in zip(old,new))/12
    valid_pixels=all(math.isfinite(t) and 0<=t<=1 for rows in (baseline,candidate) for row in rows for t in row)
    return {"checks_passed":readback and valid_pixels,"node_readback_matches":readback,
            "settings":actual,"swatches":differences,"mean_absolute_rgb_difference":mean_abs,
            "difference_observed":mean_abs>.005,"resolution":[WIDTH,HEIGHT],
            "cpu_threads":2,"samples":4,"render_performed":True,
            "aesthetic_quality_verified":False,"project_saved":False,
            "manual_review_required":True}


def run():
    if "--" not in sys.argv:
        raise ValueError("expected_script_arguments_after_separator")
    args=arguments(sys.argv[sys.argv.index("--")+1:])
    import bpy
    scene=create_scene(bpy)
    result=report(*render_comparison(bpy,scene,args),args)
    print(PREFIX+json.dumps(result,sort_keys=True,allow_nan=False),flush=True)
    if not result["checks_passed"]:
        raise RuntimeError("synthetic_grade_check_failed")


if __name__=="__main__":
    run()
