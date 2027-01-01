"""Fresh synthetic parented pendulum with sampled evaluated invariants."""
import argparse
import json
import math
import sys

PREFIX="PENDULUM_STUDY_REPORT="
G=9.81
TOLERANCE=1e-5


def arguments(argv):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--length",type=float,default=1)
    parser.add_argument("--angle-deg",type=float,default=12)
    parser.add_argument("--fps",type=int,default=24)
    parser.add_argument("--cycles",type=int,default=1)
    a=parser.parse_args(argv)
    if (not math.isfinite(a.length) or not .25<=a.length<=3 or
            not math.isfinite(a.angle_deg) or not 1<=a.angle_deg<=20 or
            not 12<=a.fps<=60 or not 1<=a.cycles<=3):
        parser.error("parameters outside supported bounds")
    return a


def timing(length,fps,cycles):
    period=2*math.pi*math.sqrt(length/G)
    intervals=round(period*fps)
    return period,intervals,intervals*cycles+1


def target_angle(frame,intervals,amplitude):
    return amplitude*math.cos(2*math.pi*(frame-1)/intervals)


def object_mesh(bpy,scene,name,vertices,faces):
    mesh=bpy.data.meshes.new(name+"Mesh")
    mesh.from_pydata(vertices,[],faces)
    mesh.update()
    obj=bpy.data.objects.new(name,mesh)
    scene.collection.objects.link(obj)
    return obj


def create_scene(bpy,args):
    if (not bpy.app.background or bpy.data.filepath or
            "--factory-startup" not in sys.argv or "--disable-autoexec" not in sys.argv):
        raise ValueError("requires_background_factory_startup_disable_autoexec_no_project")
    period,intervals,frames=timing(args.length,args.fps,args.cycles)
    if frames>650:
        raise ValueError("frame_budget_exceeded")
    scene=bpy.data.scenes.new("SyntheticPendulumStudy")
    if bpy.context.window is not None:
        bpy.context.window.scene=scene
    scene.frame_start,scene.frame_end=1,frames
    scene.render.fps=args.fps
    scene.render.fps_base=1
    pivot=bpy.data.objects.new("SyntheticPivot",None)
    scene.collection.objects.link(pivot)
    pivot.location=(0,0,3.5)
    pivot.rotation_mode="XYZ"
    h=.025
    hl=args.length/2
    rod=object_mesh(bpy,scene,"SyntheticRod",
                    [(-h,-h,-hl),(h,-h,-hl),(h,h,-hl),(-h,h,-hl),
                     (-h,-h,hl),(h,-h,hl),(h,h,hl),(-h,h,hl)],
                    [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
    rod.parent=pivot
    rod.location=(0,0,-hl)
    radius=.08
    bob=object_mesh(bpy,scene,"SyntheticBob",
                    [(radius,0,0),(-radius,0,0),(0,radius,0),(0,-radius,0),(0,0,radius),(0,0,-radius)],
                    [(0,2,4),(2,1,4),(1,3,4),(3,0,4),(2,0,5),(1,2,5),(3,1,5),(0,3,5)])
    bob.parent=pivot
    bob.location=(0,0,-args.length)
    amplitude=math.radians(args.angle_deg)
    for frame in range(1,frames+1):
        pivot.rotation_euler.y=target_angle(frame,intervals,amplitude)
        pivot.keyframe_insert(data_path="rotation_euler",index=1,frame=frame,group="PendulumAngle")
    curve=pivot.animation_data.action.fcurves[0]
    for key in curve.keyframe_points:
        key.interpolation="LINEAR"
    return scene,pivot,rod,bob,curve


def evaluate(bpy,scene,pivot,rod,bob,curve,args):
    from mathutils import Vector
    period,intervals,frames=timing(args.length,args.fps,args.cycles)
    amp=math.radians(args.angle_deg)
    length_errors=[]
    midpoint_errors=[]
    endpoint_errors=[]
    angle_errors=[]
    measured=[]
    samples=[]
    for frame in range(1,frames+1):
        scene.frame_set(frame)
        dg=bpy.context.evaluated_depsgraph_get()
        pm=pivot.evaluated_get(dg).matrix_world
        rm=rod.evaluated_get(dg).matrix_world
        bm=bob.evaluated_get(dg).matrix_world
        origin=pm.translation
        position=bm.translation
        offset=position-origin
        length_errors.append(abs(offset.length-args.length))
        midpoint_errors.append((rm.translation-(origin+position)*.5).length)
        endpoint_errors.append(max((rm @ Vector((0,0,-args.length/2))-position).length,
                                   (rm @ Vector((0,0,args.length/2))-origin).length))
        angle=math.atan2(-offset.x,-offset.z)
        measured.append(angle)
        angle_errors.append(abs(angle-target_angle(frame,intervals,amp)))
        if frame in (1,1+intervals//4,1+intervals//2,1+3*intervals//4,1+intervals,frames):
            samples.append({"frame":frame,"angle_deg":math.degrees(angle)})
    checks={"constant_pivot_distance":max(length_errors)<=TOLERANCE,
            "rod_center_matches":max(midpoint_errors)<=TOLERANCE,
            "rod_endpoints_aligned":max(endpoint_errors)<=TOLERANCE,
            "angle_profile_matches":max(angle_errors)<=TOLERANCE,
            "cycle_closure":abs(measured[0]-measured[-1])<=TOLERANCE,
            "negative_and_positive_swing":min(measured)<0<max(measured),
            "rotation_key_count":len(curve.keyframe_points)==frames}
    return {"checks_passed":all(checks.values()),"checks":checks,"length":args.length,
            "amplitude_deg":args.angle_deg,"fps":args.fps,"cycles":args.cycles,
            "ideal_small_angle_period_seconds":period,"effective_period_seconds":intervals/args.fps,
            "period_frame_intervals":intervals,"sample_count":frames,
            "max_length_error":max(length_errors),"max_rod_midpoint_error":max(midpoint_errors),
            "max_rod_endpoint_error":max(endpoint_errors),"max_angle_error_rad":max(angle_errors),
            "min_sampled_angle_deg":math.degrees(min(measured)),"max_sampled_angle_deg":math.degrees(max(measured)),
            "angle_samples":samples,"illustrative_kinematic_only":True,
            "physics_verified":False,"render_performed":False,"project_saved":False,
            "manual_review_required":True}


def run():
    if "--" not in sys.argv:
        raise ValueError("expected_script_arguments_after_separator")
    args=arguments(sys.argv[sys.argv.index("--")+1:])
    import bpy
    scene,pivot,rod,bob,curve=create_scene(bpy,args)
    report=evaluate(bpy,scene,pivot,rod,bob,curve,args)
    print(PREFIX+json.dumps(report,sort_keys=True,allow_nan=False),flush=True)
    if not report["checks_passed"]:
        raise RuntimeError("synthetic_pendulum_check_failed")


if __name__=="__main__":
    run()
