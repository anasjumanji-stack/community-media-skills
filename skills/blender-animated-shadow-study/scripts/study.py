"""Tiny local synthetic render of a moving blocker under fixed sun."""
import argparse
import json
import math
from pathlib import Path
import sys
import tempfile

PREFIX="ANIMATED_SHADOW_REPORT="
WIDTH,HEIGHT=96,64
TOL=1e-5


def args_for(argv):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--frames",type=int,default=49)
    a=p.parse_args(argv)
    if not 25<=a.frames<=121:
        p.error("frames outside supported bounds")
    return a


def position(frame,frames):
    t=(frame-1)/(frames-1)
    return -1.5+3*t*t*(3-2*t)


def diffuse(bpy,name,color):
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    nodes=mat.node_tree.nodes
    nodes.clear()
    shader=nodes.new("ShaderNodeBsdfDiffuse")
    shader.inputs["Color"].default_value=(*color,1)
    output=nodes.new("ShaderNodeOutputMaterial")
    mat.node_tree.links.new(shader.outputs["BSDF"],output.inputs["Surface"])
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
    scene=bpy.data.scenes.new("SyntheticAnimatedShadow")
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
    world=bpy.data.worlds.new("DimWorld")
    world.use_nodes=True
    world.node_tree.nodes.get("Background").inputs["Color"].default_value=(.01,.01,.01,1)
    scene.world=world
    mesh_obj(bpy,scene,"Floor",[(-3.2,-2.2,0),(3.2,-2.2,0),(3.2,2.2,0),(-3.2,2.2,0)],
             [(0,1,2,3)],diffuse(bpy,"FloorDiffuse",(.6,.6,.6)))
    h=.375
    z=.3
    blocker=mesh_obj(bpy,scene,"MovingBlocker",
                     [(-h,-h,-z),(h,-h,-z),(h,h,-z),(-h,h,-z),(-h,-h,z),(h,-h,z),(h,h,z),(-h,h,z)],
                     [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],
                     diffuse(bpy,"BlockerMaterial",(.35,.35,.35)))
    blocker.location=(0,-.5,.8)
    cd=bpy.data.cameras.new("FixedCameraData")
    cd.type="ORTHO"
    cd.ortho_scale=6
    cam=bpy.data.objects.new("FixedCamera",cd)
    scene.collection.objects.link(cam)
    cam.location=(0,0,6)
    scene.camera=cam
    ld=bpy.data.lights.new("FixedSunData","SUN")
    ld.energy=2
    ld.angle=math.radians(1)
    sun=bpy.data.objects.new("FixedSun",ld)
    scene.collection.objects.link(sun)
    sun.rotation_euler=(math.radians(50),0,0)
    for frame in range(1,a.frames+1):
        blocker.location.x=position(frame,a.frames)
        blocker.keyframe_insert(data_path="location",index=0,frame=frame)
    for key in blocker.animation_data.action.fcurves[0].keyframe_points:
        key.interpolation="LINEAR"
    return scene,cam,sun,blocker


def read_pixels(bpy,path):
    image=bpy.data.images.load(str(path),check_existing=False)
    try:
        width,height=image.size
        if (width,height)!=(WIDTH,HEIGHT):
            raise RuntimeError("unexpected_render_dimensions")
        rgba=image.pixels[:]
        return [.2126*rgba[i]+.7152*rgba[i+1]+.0722*rgba[i+2] for i in range(0,len(rgba),4)]
    finally:
        bpy.data.images.remove(image)


def compare_images(start,end):
    # Image rows y=38..43 cover displaced shadow, not blocker footprint at y~24.
    region=[(x,y,y*WIDTH+x) for y in range(38,44) for x in range(4,WIDTH-4)]
    def mean_patch(pixels,cx):
        values=[pixels[y*WIDTH+x] for y in range(38,44) for x in range(cx-4,cx+5)]
        return sum(values)/len(values)
    def centroid(direction):
        weighted=[]
        for x,y,i in region:
            delta=(end[i]-start[i])*direction
            if delta>.08:
                weighted.append((x,delta))
        total=sum(w for _,w in weighted)
        return sum(x*w for x,w in weighted)/total if total else None
    left=[mean_patch(start,24),mean_patch(end,24)]
    right=[mean_patch(start,72),mean_patch(end,72)]
    return left,right,centroid(1),centroid(-1)


def evaluate(bpy,scene,cam,sun,blocker,a):
    scene.frame_set(1)
    cam_ref=cam.matrix_world.copy()
    sun_ref=sun.matrix_world.copy()
    max_fixed_error=max_blocker_error=0.
    for frame in range(1,a.frames+1):
        scene.frame_set(frame)
        dg=bpy.context.evaluated_depsgraph_get()
        for item,ref in ((cam,cam_ref),(sun,sun_ref)):
            mat=item.evaluated_get(dg).matrix_world
            max_fixed_error=max(max_fixed_error,*(abs(mat[i][j]-ref[i][j]) for i in range(4) for j in range(4)))
        p=blocker.evaluated_get(dg).matrix_world.translation
        max_blocker_error=max(max_blocker_error,abs(p.x-position(frame,a.frames)),abs(p.y+.5),abs(p.z-.8))
    images=[]
    with tempfile.TemporaryDirectory(prefix="shadow-study-") as folder:
        for frame in (1,a.frames):
            scene.frame_set(frame)
            path=Path(folder)/f"frame-{frame}.png"
            scene.render.filepath=str(path)
            bpy.ops.render.render(write_still=True,scene=scene.name)
            images.append(read_pixels(bpy,path))
    left,right,start_c,end_c=compare_images(*images)
    checks={"fixed_sun_and_camera":max_fixed_error<=TOL,"evaluated_blocker_trajectory":max_blocker_error<=TOL,
            "left_region_brightens":left[1]-left[0]>.08,"right_region_darkens":right[0]-right[1]>.08,
            "shadow_change_centroid_shifts_right":start_c is not None and end_c is not None and end_c-start_c>25}
    return {"checks_passed":all(checks.values()),"checks":checks,"frames":a.frames,
            "resolution":[WIDTH,HEIGHT],"cpu_threads":2,"samples":8,
            "left_luminance_start_end":left,"right_luminance_start_end":right,
            "shadow_change_centroid_x_start":start_c,"shadow_change_centroid_x_end":end_c,
            "centroid_shift_pixels":end_c-start_c if start_c is not None and end_c is not None else None,
            "max_fixed_transform_error":max_fixed_error,"max_blocker_position_error":max_blocker_error,
            "render_performed":True,"rendered_frame_count":2,"project_saved":False,
            "synthetic_scene_only":True,"manual_review_required":True}


def run():
    if "--" not in sys.argv:
        raise ValueError("expected_script_arguments")
    a=args_for(sys.argv[sys.argv.index("--")+1:])
    import bpy
    scene,cam,sun,blocker=create(bpy,a)
    report=evaluate(bpy,scene,cam,sun,blocker,a)
    print(PREFIX+json.dumps(report,sort_keys=True,allow_nan=False),flush=True)
    if not report["checks_passed"]:
        raise RuntimeError("animated_shadow_check_failed")


if __name__=="__main__":
    run()
