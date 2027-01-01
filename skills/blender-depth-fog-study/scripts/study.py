"""Tiny synthetic Blender render comparing clear and distance-hazed materials."""
import argparse
import json
import math
from pathlib import Path
import sys
import tempfile

PREFIX = "DEPTH_FOG_REPORT="
WIDTH, HEIGHT = 96, 64
DEPTHS = (3.,6.,9.)
BASE = (.12,.12,.12)
HAZE = (.72,.72,.72)


def arguments(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--density", type=float, default=.15)
    args = parser.parse_args(argv)
    if not math.isfinite(args.density) or not .05 <= args.density <= .4:
        parser.error("density must be finite within 0.05..0.4")
    return args


def haze_color(depth, density):
    transmission = math.exp(-density*depth)
    return tuple(a*transmission + b*(1-transmission) for a,b in zip(BASE,HAZE))


def create_scene(bpy):
    if (not bpy.app.background or bpy.data.filepath or
            "--factory-startup" not in sys.argv or "--disable-autoexec" not in sys.argv):
        raise ValueError("requires_background_factory_startup_disable_autoexec_no_project")
    scene = bpy.data.scenes.new("SyntheticFogStudy")
    if bpy.context.window is not None:
        bpy.context.window.scene = scene
    render = scene.render
    render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 4
    scene.cycles.use_denoising = False
    render.threads_mode = "FIXED"
    render.threads = 2
    render.resolution_x, render.resolution_y = WIDTH, HEIGHT
    render.resolution_percentage = 100
    render.image_settings.file_format = "PNG"
    render.image_settings.color_mode = "RGB"
    render.image_settings.color_depth = "8"
    render.film_transparent = False
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.exposure = 0
    scene.view_settings.gamma = 1
    camera_data = bpy.data.cameras.new("StudyCamera")
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = 6
    camera = bpy.data.objects.new("StudyCamera", camera_data)
    scene.collection.objects.link(camera)
    camera.rotation_euler = (math.pi/2,0,0)
    scene.camera = camera
    world = bpy.data.worlds.new("StudyWorld")
    world.use_nodes = True
    world.node_tree.nodes.get("Background").inputs["Color"].default_value = (0,0,0,1)
    scene.world = world
    shaders = []
    for pos, (x,y) in enumerate(zip((-2.,0.,2.),DEPTHS),1):
        mesh = bpy.data.meshes.new(f"PlaneMesh{pos}")
        mesh.from_pydata([(-.7,0,-.7),(.7,0,-.7),(.7,0,.7),(-.7,0,.7)],[],[(0,1,2,3)])
        mesh.update()
        obj = bpy.data.objects.new(f"Plane{pos}",mesh)
        scene.collection.objects.link(obj)
        obj.location = (x,y,0)
        mat = bpy.data.materials.new(f"DistanceMaterial{pos}")
        mat.use_nodes = True
        nodes = mat.node_tree.nodes
        nodes.clear()
        emission = nodes.new("ShaderNodeEmission")
        emission.inputs["Color"].default_value = (*BASE,1)
        emission.inputs["Strength"].default_value = 1
        output = nodes.new("ShaderNodeOutputMaterial")
        mat.node_tree.links.new(emission.outputs["Emission"],output.inputs["Surface"])
        obj.data.materials.append(mat)
        shaders.append(emission)
    return scene, shaders


def read_centers(bpy, path):
    img = bpy.data.images.load(str(path), check_existing=False)
    try:
        width,height = img.size
        if (width,height) != (WIDTH,HEIGHT):
            raise RuntimeError("unexpected_render_dimensions")
        pixels = img.pixels[:]
        values=[]
        for center in (16,48,80):
            luminances = []
            for y in range(HEIGHT//2-2,HEIGHT//2+3):
                for x in range(center-2,center+3):
                    i = (y*width+x)*4
                    r,g,b = pixels[i:i+3]
                    luminances.append(.2126*r+.7152*g+.0722*b)
            values.append(sum(luminances)/len(luminances))
        return values
    finally:
        bpy.data.images.remove(img)


def render_measure(bpy, scene, shaders, density):
    results=[]
    with tempfile.TemporaryDirectory(prefix="fog-study-") as folder:
        for name, value in (("clear",0.),("hazed",density)):
            for shader,depth in zip(shaders,DEPTHS):
                shader.inputs["Color"].default_value = (*haze_color(depth,value),1)
            path = Path(folder)/(name+".png")
            scene.render.filepath = str(path)
            bpy.ops.render.render(write_still=True,scene=scene.name)
            results.append(read_centers(bpy,path))
    return results


def evaluate(clear,hazed,density):
    difference = [h-c for c,h in zip(clear,hazed)]
    checks = {
        "clear_centers_nearly_equal": max(clear)-min(clear) < .025,
        "hazed_all_brighter_than_control": all(d > .01 for d in difference),
        "hazed_monotonic_depth": all(b-a > .008 for a,b in zip(hazed,hazed[1:])),
        "hazed_far_near_separation": hazed[-1]-hazed[0] > .02,
    }
    return {"checks_passed":all(checks.values()),"checks":checks,
            "density":density,"depths":list(DEPTHS),
            "clear_center_luminance":clear,"hazed_center_luminance":hazed,
            "haze_minus_clear_luminance":difference,
            "clear_far_minus_near":clear[-1]-clear[0],
            "hazed_far_minus_near":hazed[-1]-hazed[0],
            "linear_material_colors":[haze_color(d,density) for d in DEPTHS],
            "resolution":[WIDTH,HEIGHT],"cpu_threads":2,"samples":4,
            "render_performed":True,"synthetic_study_only":True,
            "project_saved":False,"manual_review_required":True}


def run():
    if "--" not in sys.argv:
        raise ValueError("expected_script_arguments_after_separator")
    args=arguments(sys.argv[sys.argv.index("--")+1:])
    import bpy
    scene,shaders=create_scene(bpy)
    clear,hazed=render_measure(bpy,scene,shaders,args.density)
    report=evaluate(clear,hazed,args.density)
    print(PREFIX+json.dumps(report,sort_keys=True,allow_nan=False),flush=True)
    if not report["checks_passed"]:
        raise RuntimeError("synthetic_depth_study_check_failed")


if __name__=="__main__":
    run()
