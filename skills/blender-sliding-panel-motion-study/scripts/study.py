"""Synthetic rigid sliding panel with evaluated location constraint."""
import argparse
import json
import math
import sys

PREFIX="SLIDING_PANEL_REPORT="
TOL=1e-5


def args_for(argv):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--travel",type=float,default=2)
    p.add_argument("--move-frames",type=int,default=24)
    p.add_argument("--stop-frames",type=int,default=6)
    a=p.parse_args(argv)
    if not .5<=a.travel<=4 or not 12<=a.move_frames<=120 or not 2<=a.stop_frames<=30:
        p.error("settings outside supported bounds")
    return a


def command(frame,a):
    i=frame-1
    if i<a.stop_frames:
        x=-.15*(1-i/a.stop_frames)
    elif i<=a.stop_frames+a.move_frames:
        u=(i-a.stop_frames)/a.move_frames
        x=a.travel*u*u*(3-2*u)
    else:
        x=a.travel+.15*(i-a.stop_frames-a.move_frames)/a.stop_frames
    return x,.08*math.sin(i*.3),1+.05*math.cos(i*.2)


def box(bpy,scene,name,half):
    x,y,z=half
    mesh=bpy.data.meshes.new(name+"Mesh")
    mesh.from_pydata([(-x,-y,-z),(x,-y,-z),(x,y,-z),(-x,y,-z),(-x,-y,z),(x,-y,z),(x,y,z),(-x,y,z)],
                    [],[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
    mesh.update()
    obj=bpy.data.objects.new(name,mesh)
    scene.collection.objects.link(obj)
    return obj


def create(bpy,a):
    if (not bpy.app.background or bpy.data.filepath or "--factory-startup" not in sys.argv
            or "--disable-autoexec" not in sys.argv):
        raise ValueError("fresh_factory_background_required")
    scene=bpy.data.scenes.new("SyntheticSlidingPanel")
    if bpy.context.window is not None:
        bpy.context.window.scene=scene
    scene.frame_start,scene.frame_end=1,1+2*a.stop_frames+a.move_frames
    scene.render.fps=24
    scene.render.fps_base=1
    panel=box(bpy,scene,"RigidPanel",(.15,.05,.35))
    rail=box(bpy,scene,"RailReference",((a.travel+.3)/2,.10,.035))
    rail.location=(a.travel/2,0,.6)
    constraint=panel.constraints.new("LIMIT_LOCATION")
    constraint.owner_space="WORLD"
    constraint.use_min_x=constraint.use_max_x=True
    constraint.use_min_y=constraint.use_max_y=True
    constraint.use_min_z=constraint.use_max_z=True
    constraint.min_x,constraint.max_x=0,a.travel
    constraint.min_y=constraint.max_y=0
    constraint.min_z=constraint.max_z=1
    for frame in range(1,scene.frame_end+1):
        panel.location=command(frame,a)
        panel.keyframe_insert(data_path="location",frame=frame)
    for curve in panel.animation_data.action.fcurves:
        for key in curve.keyframe_points:
            key.interpolation="LINEAR"
    return scene,panel


def evaluate(bpy,scene,panel,a):
    points=[]
    axis_error=position_error=0.
    for frame in range(1,scene.frame_end+1):
        scene.frame_set(frame)
        p=panel.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world.translation
        points.append(float(p.x))
        target=max(0,min(a.travel,command(frame,a)[0]))
        position_error=max(position_error,abs(p.x-target))
        axis_error=max(axis_error,abs(p.y),abs(p.z-1))
    start=a.stop_frames
    end=start+a.move_frames
    travel=points[start:end+1]
    speed=[abs(y-x)*24 for x,y in zip(travel,travel[1:])]
    peak=max(speed)
    ratios=[speed[0]/peak,speed[-1]/peak]
    hold_error=max(max(abs(x) for x in points[:start+1]),max(abs(x-a.travel) for x in points[end:]))
    checks={"clamped_positions_match":position_error<=TOL,"off_axis_locked":axis_error<=TOL,
            "within_rail":min(points)>=-TOL and max(points)<=a.travel+TOL,
            "end_stops_reached":abs(points[0])<=TOL and abs(points[-1]-a.travel)<=TOL,
            "holds_stationary":hold_error<=TOL,
            "monotonic_travel":all(y>=x-TOL for x,y in zip(travel,travel[1:])),
            "eased_sampled_stops":all(r<.3 for r in ratios)}
    return {"checks_passed":all(checks.values()),"checks":checks,"frames":len(points),
            "evaluated_min_x":min(points),"evaluated_max_x":max(points),"travel":a.travel,
            "max_position_error":position_error,"max_axis_error":axis_error,"max_hold_error":hold_error,
            "peak_travel_speed":peak,"endpoint_to_peak_speed_ratios":ratios,
            "synthetic_constraint_only":True,"collision_verified":False,"render_performed":False,
            "project_saved":False,"manual_review_required":True}


def run():
    if "--" not in sys.argv:
        raise ValueError("expected_script_arguments")
    a=args_for(sys.argv[sys.argv.index("--")+1:])
    import bpy
    scene,panel=create(bpy,a)
    report=evaluate(bpy,scene,panel,a)
    print(PREFIX+json.dumps(report,sort_keys=True,allow_nan=False),flush=True)
    if not report["checks_passed"]:
        raise RuntimeError("sliding_panel_check_failed")


if __name__=="__main__":
    run()
