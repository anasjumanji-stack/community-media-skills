"""Fresh synthetic independent depth layers and camera projection sampling."""
import argparse
import json
import math
import sys

PREFIX="PARALLAX_STUDY_REPORT="
DEPTHS=(4.,7.,10.)
TRAVELS=(1.2,.9,.6)
START_X=(-.8,-.5,-.2)
TOL=1e-5


def args_for(argv):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--frames",type=int,default=49)
    p.add_argument("--fps",type=int,default=24)
    p.add_argument("--travel-scale",type=float,default=1)
    a=p.parse_args(argv)
    if not 25<=a.frames<=121 or not 12<=a.fps<=60 or not .5<=a.travel_scale<=1.5:
        p.error("parameters outside supported bounds")
    return a


def progress(frame,frames):
    t=(frame-1)/(frames-1)
    return t*t*(3-2*t)


def create(bpy,a):
    if (not bpy.app.background or bpy.data.filepath or "--factory-startup" not in sys.argv
            or "--disable-autoexec" not in sys.argv):
        raise ValueError("fresh_factory_background_required")
    scene=bpy.data.scenes.new("SyntheticParallaxStudy")
    if bpy.context.window is not None:
        bpy.context.window.scene=scene
    scene.frame_start,scene.frame_end=1,a.frames
    scene.render.fps=a.fps
    scene.render.resolution_x,scene.render.resolution_y=720,1280
    scene.render.resolution_percentage=100
    cam_data=bpy.data.cameras.new("FixedStudyCameraData")
    cam_data.type="PERSP"
    cam_data.lens=35
    cam=bpy.data.objects.new("FixedStudyCamera",cam_data)
    scene.collection.objects.link(cam)
    cam.rotation_euler=(math.pi/2,0,0)
    scene.camera=cam
    layers=[]
    for i,(d,x,z) in enumerate(zip(DEPTHS,START_X,(-.7,0,.7))):
        mesh=bpy.data.meshes.new(f"DepthPlaneMesh{i}")
        mesh.from_pydata([(-.2,0,-.2),(.2,0,-.2),(.2,0,.2),(-.2,0,.2)],[],[(0,1,2,3)])
        mesh.update()
        obj=bpy.data.objects.new(f"DepthPlane{i}",mesh)
        scene.collection.objects.link(obj)
        obj.location=(x,d,z)
        for frame in range(1,a.frames+1):
            obj.location.x=x+TRAVELS[i]*a.travel_scale*progress(frame,a.frames)
            obj.keyframe_insert(data_path="location",index=0,frame=frame)
        for key in obj.animation_data.action.fcurves[0].keyframe_points:
            key.interpolation="LINEAR"
        layers.append(obj)
    return scene,cam,layers


def evaluate(bpy,scene,cam,layers,a):
    from bpy_extras.object_utils import world_to_camera_view
    points=[[] for _ in layers]
    projected=[[] for _ in layers]
    max_depth_error=max_camera_error=max_lens_error=0.
    original_cam=cam.matrix_world.copy()
    lens=cam.data.lens
    for frame in range(1,a.frames+1):
        scene.frame_set(frame)
        dg=bpy.context.evaluated_depsgraph_get()
        ecam=cam.evaluated_get(dg)
        max_camera_error=max(max_camera_error,*(abs(ecam.matrix_world[i][j]-original_cam[i][j])
                                              for i in range(4) for j in range(4)))
        max_lens_error=max(max_lens_error,abs(ecam.data.lens-lens))
        for i,obj in enumerate(layers):
            p=obj.evaluated_get(dg).matrix_world.translation.copy()
            q=world_to_camera_view(scene,ecam,p)
            points[i].append(p)
            projected[i].append(float(q.x))
            max_depth_error=max(max_depth_error,abs(q.z-DEPTHS[i]))
    world=[float(p[-1].x-p[0].x) for p in points]
    image=[p[-1]-p[0] for p in projected]
    checks={"camera_fixed":max_camera_error<=TOL and max_lens_error<=TOL,
            "depth_constant":max_depth_error<=TOL,
            "each_object_translates":all(abs(x-y*a.travel_scale)<=TOL for x,y in zip(world,TRAVELS)),
            "distinct_world_travel":world[0]>world[1]>world[2]>0,
            "projected_near_far_order":image[0]>image[1]>image[2]>0,
            "projected_monotonic":all(all(y>=x-TOL for x,y in zip(p,p[1:])) for p in projected)}
    return {"checks_passed":all(checks.values()),"checks":checks,"frames":a.frames,
            "depths":DEPTHS,"world_x_displacements":world,"normalized_camera_x_displacements":image,
            "max_depth_error":max_depth_error,"max_camera_transform_error":max_camera_error,
            "max_lens_error":max_lens_error,"render_performed":False,"project_saved":False,
            "synthetic_geometry_only":True,"manual_review_required":True}


def run():
    if "--" not in sys.argv:
        raise ValueError("expected_script_arguments")
    a=args_for(sys.argv[sys.argv.index("--")+1:])
    import bpy
    scene,cam,layers=create(bpy,a)
    scene.frame_set(1)
    report=evaluate(bpy,scene,cam,layers,a)
    print(PREFIX+json.dumps(report,sort_keys=True,allow_nan=False),flush=True)
    if not report["checks_passed"]:
        raise RuntimeError("parallax_study_check_failed")


if __name__=="__main__":
    run()
