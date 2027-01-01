"""Synthetic keyframed path and evaluated position sampling study."""
import argparse
import json
import math
import sys

PREFIX="MOTION_PATH_REPORT="


def arguments(argv):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode",choices=("smooth","camera-only","jump"),default="smooth")
    parser.add_argument("--frames",type=int,default=49)
    parser.add_argument("--fps",type=int,default=24)
    parser.add_argument("--max-step",type=float,default=.3)
    parser.add_argument("--epsilon",type=float,default=.0001)
    a=parser.parse_args(argv)
    if not 25<=a.frames<=241 or a.frames%2!=1 or not 12<=a.fps<=60:
        parser.error("frames must be odd 25..241 and fps 12..60")
    if (not math.isfinite(a.max_step) or not .01<=a.max_step<=5 or
            not math.isfinite(a.epsilon) or not .000001<=a.epsilon<=.01 or
            a.epsilon>=a.max_step):
        parser.error("invalid bounded displacement thresholds")
    return a


def positions(frame,frames,mode):
    t=(frame-1)/(frames-1)
    u=t*t*(3-2*t)
    cube=(0.,0.,0.) if mode=="camera-only" else (3*u, .5*math.sin(math.pi*u), .25*math.sin(2*math.pi*u))
    if mode=="jump" and frame>=(frames+1)//2:
        cube=(cube[0]+2,cube[1],cube[2])
    camera=(u,-5.,3.)
    return cube,camera


def summarize(points,epsilon,max_step):
    steps=[math.dist(a,b) for a,b in zip(points,points[1:])]
    run=longest=0
    for step in steps:
        if step<=epsilon:
            run+=1
            longest=max(longest,run)
        else:
            run=0
    return {
        "sample_count":len(points),"path_length":sum(steps),
        "max_step":max(steps,default=0),
        "moving_transitions":sum(s>epsilon for s in steps),
        "longest_stationary_transitions":longest,
        "large_step_frame_intervals":[[i,i+1] for i,s in enumerate(steps,1) if s>max_step],
    }


def classification(object_stats,camera_stats):
    if object_stats["moving_transitions"]:
        return "object_motion"
    if camera_stats["moving_transitions"]:
        return "camera_only"
    return "stationary"


def cube(bpy,scene):
    mesh=bpy.data.meshes.new("SyntheticPathCubeMesh")
    mesh.from_pydata([(-.2,-.2,-.2),(.2,-.2,-.2),(.2,.2,-.2),(-.2,.2,-.2),
                     (-.2,-.2,.2),(.2,-.2,.2),(.2,.2,.2),(-.2,.2,.2)],
                    [],[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
    mesh.update()
    obj=bpy.data.objects.new("SyntheticPathCube",mesh)
    scene.collection.objects.link(obj)
    return obj


def create_scene(bpy,args):
    if (not bpy.app.background or bpy.data.filepath or
            "--factory-startup" not in sys.argv or "--disable-autoexec" not in sys.argv):
        raise ValueError("requires_background_factory_startup_disable_autoexec_no_project")
    scene=bpy.data.scenes.new("SyntheticPathStudy")
    if bpy.context.window is not None:
        bpy.context.window.scene=scene
    scene.frame_start,scene.frame_end=1,args.frames
    scene.render.fps=args.fps
    scene.render.fps_base=1
    obj=cube(bpy,scene)
    cam=bpy.data.objects.new("SyntheticCamera",bpy.data.cameras.new("SyntheticCameraData"))
    scene.collection.objects.link(cam)
    scene.camera=cam
    for frame in range(1,args.frames+1):
        for item,point in zip((obj,cam),positions(frame,args.frames,args.mode)):
            item.location=point
            item.keyframe_insert(data_path="location",frame=frame,group="SyntheticPath")
    for item in (obj,cam):
        for curve in item.animation_data.action.fcurves:
            for key in curve.keyframe_points:
                key.interpolation="LINEAR"
    return scene,obj,cam


def evaluate(bpy,scene,obj,cam,args):
    object_points=[]
    camera_points=[]
    error=0.
    for frame in range(1,args.frames+1):
        scene.frame_set(frame)
        depsgraph=bpy.context.evaluated_depsgraph_get()
        evaluated=[tuple(float(v) for v in item.evaluated_get(depsgraph).matrix_world.translation)
                   for item in (obj,cam)]
        object_points.append(evaluated[0])
        camera_points.append(evaluated[1])
        error=max(error,*(math.dist(a,b) for a,b in zip(evaluated,positions(frame,args.frames,args.mode))))
    object_stats=summarize(object_points,args.epsilon,args.max_step)
    camera_stats=summarize(camera_points,args.epsilon,args.max_step)
    actual=classification(object_stats,camera_stats)
    expected="camera_only" if args.mode=="camera-only" else "object_motion"
    return {"study_evaluation_passed":error<=1e-5 and actual==expected,
            "classification":actual,"mode":args.mode,"frames":args.frames,"fps":args.fps,
            "max_step_threshold":args.max_step,"movement_epsilon":args.epsilon,
            "max_position_readback_error":error,"object":object_stats,"camera":camera_stats,
            "object_large_step_review":bool(object_stats["large_step_frame_intervals"]),
            "synthetic_scene_only":True,"render_performed":False,"project_saved":False,
            "manual_review_required":True}


def run():
    if "--" not in sys.argv:
        raise ValueError("expected_script_arguments_after_separator")
    args=arguments(sys.argv[sys.argv.index("--")+1:])
    import bpy
    scene,obj,cam=create_scene(bpy,args)
    report=evaluate(bpy,scene,obj,cam,args)
    print(PREFIX+json.dumps(report,sort_keys=True,allow_nan=False),flush=True)
    if not report["study_evaluation_passed"]:
        raise RuntimeError("synthetic_path_evaluation_failed")


if __name__=="__main__":
    run()
