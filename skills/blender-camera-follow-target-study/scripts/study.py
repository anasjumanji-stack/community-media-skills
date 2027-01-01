"""Synthetic translating target and evaluated camera-follow transform."""
import argparse
from itertools import product
import json
import math
import sys

PREFIX="CAMERA_FOLLOW_REPORT="
TOL=1e-5
OFFSET=(0.,-4.,2.)
HALF=.25


def args_for(argv):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--frames",type=int,default=49)
    p.add_argument("--fps",type=int,default=24)
    p.add_argument("--travel",type=float,default=2)
    a=p.parse_args(argv)
    if not 25<=a.frames<=121 or not 12<=a.fps<=60 or not .5<=a.travel<=3:
        p.error("parameters outside supported bounds")
    return a


def target_position(frame,a):
    t=(frame-1)/(a.frames-1)
    u=t*t*(3-2*t)
    return a.travel*u,.30*math.sin(math.pi*u),.15*math.sin(2*math.pi*u)


def create(bpy,a):
    if (not bpy.app.background or bpy.data.filepath or "--factory-startup" not in sys.argv
            or "--disable-autoexec" not in sys.argv):
        raise ValueError("fresh_factory_background_required")
    scene=bpy.data.scenes.new("SyntheticCameraFollow")
    if bpy.context.window is not None:
        bpy.context.window.scene=scene
    scene.frame_start,scene.frame_end=1,a.frames
    scene.render.fps=a.fps
    scene.render.resolution_x,scene.render.resolution_y=720,1280
    scene.render.resolution_percentage=100
    h=HALF
    mesh=bpy.data.meshes.new("FollowTargetMesh")
    mesh.from_pydata([(-h,-h,-h),(h,-h,-h),(h,h,-h),(-h,h,-h),
                     (-h,-h,h),(h,-h,h),(h,h,h),(-h,h,h)],[],
                    [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
    mesh.update()
    target=bpy.data.objects.new("FollowTarget",mesh)
    scene.collection.objects.link(target)
    cam=bpy.data.objects.new("FollowingCamera",bpy.data.cameras.new("FollowingCameraData"))
    scene.collection.objects.link(cam)
    cam.data.lens=35
    cam.parent=target
    cam.location=OFFSET
    constraint=cam.constraints.new("TRACK_TO")
    constraint.target=target
    constraint.track_axis="TRACK_NEGATIVE_Z"
    constraint.up_axis="UP_Y"
    scene.camera=cam
    # Independent parented camera position follows actual target keyframes.
    for frame in range(1,a.frames+1):
        target.location=target_position(frame,a)
        target.keyframe_insert(data_path="location",frame=frame)
    for curve in target.animation_data.action.fcurves:
        for key in curve.keyframe_points:
            key.interpolation="LINEAR"
    return scene,target,cam


def evaluate(bpy,scene,target,cam,a):
    from mathutils import Vector
    from bpy_extras.object_utils import world_to_camera_view
    max_offset_error=max_target_error=max_aim_error=max_center_error=max_lens_error=0.
    min_margin=1.
    target_points=[]
    camera_points=[]
    corners=[Vector((x,y,z)) for x,y,z in product((-HALF,HALF),repeat=3)]
    for frame in range(1,a.frames+1):
        scene.frame_set(frame)
        dg=bpy.context.evaluated_depsgraph_get()
        et=target.evaluated_get(dg)
        ec=cam.evaluated_get(dg)
        world_target=et.matrix_world.translation.copy()
        world_cam=ec.matrix_world.translation.copy()
        target_points.append(world_target)
        camera_points.append(world_cam)
        max_offset_error=max(max_offset_error,((world_cam-world_target)-Vector(OFFSET)).length)
        max_target_error=max(max_target_error,(world_target-Vector(target_position(frame,a))).length)
        direction=(world_target-world_cam).normalized()
        forward=(ec.matrix_world.to_quaternion() @ Vector((0,0,-1))).normalized()
        max_aim_error=max(max_aim_error,(forward-direction).length)
        max_lens_error=max(max_lens_error,abs(ec.data.lens-35))
        center=world_to_camera_view(scene,ec,world_target)
        max_center_error=max(max_center_error,abs(center.x-.5),abs(center.y-.5))
        for corner in corners:
            p=world_to_camera_view(scene,ec,et.matrix_world @ corner)
            if p.z<=0:
                min_margin=-1
            else:
                min_margin=min(min_margin,p.x,1-p.x,p.y,1-p.y)
    target_path=sum((y-x).length for x,y in zip(target_points,target_points[1:]))
    camera_path=sum((y-x).length for x,y in zip(camera_points,camera_points[1:]))
    checks={"target_actually_translates":target_path>.4,"camera_actually_translates":camera_path>.4,
            "constant_offset":max_offset_error<=TOL,"target_profile":max_target_error<=TOL,
            "camera_aim":max_aim_error<=TOL,"lens_fixed":max_lens_error<=TOL,
            "projected_center":max_center_error<=TOL,"corner_margin_at_least_10_percent":min_margin>=.1,
            "matching_sampled_path_length":abs(target_path-camera_path)<=TOL*len(camera_points)}
    return {"checks_passed":all(checks.values()),"checks":checks,"frames":a.frames,
            "target_path_length":target_path,"camera_path_length":camera_path,
            "world_offset":OFFSET,"max_offset_error":max_offset_error,"max_target_error":max_target_error,
            "max_aim_error":max_aim_error,"max_center_error":max_center_error,
            "max_lens_error":max_lens_error,"minimum_normalized_corner_margin":min_margin,
            "synthetic_projection_only":True,"render_performed":False,"project_saved":False,
            "manual_review_required":True}


def run():
    if "--" not in sys.argv:
        raise ValueError("expected_script_arguments")
    a=args_for(sys.argv[sys.argv.index("--")+1:])
    import bpy
    scene,target,cam=create(bpy,a)
    report=evaluate(bpy,scene,target,cam,a)
    print(PREFIX+json.dumps(report,sort_keys=True,allow_nan=False),flush=True)
    if not report["checks_passed"]:
        raise RuntimeError("camera_follow_check_failed")


if __name__=="__main__":
    run()
