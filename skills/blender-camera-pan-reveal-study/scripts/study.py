"""Synthetic fixed-location keyed camera yaw and projected reveal check."""
import argparse
from itertools import product
import json
import math
import sys

PREFIX="PAN_REVEAL_REPORT="
HALF=.15
DISTANCE=4.
TOL=1e-5


def args_for(argv):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--yaw-deg",type=float,default=35)
    p.add_argument("--frames",type=int,default=49)
    p.add_argument("--fps",type=int,default=24)
    a=p.parse_args(argv)
    if not 30<=a.yaw_deg<=50 or not 25<=a.frames<=121 or not 12<=a.fps<=60:
        p.error("parameters outside supported bounds")
    return a


def yaw(frame,a):
    t=(frame-1)/(a.frames-1)
    return math.radians(a.yaw_deg)*t*t*(3-2*t)


def cube(bpy,scene,name,location):
    h=HALF
    mesh=bpy.data.meshes.new(name+"Mesh")
    mesh.from_pydata([(-h,-h,-h),(h,-h,-h),(h,h,-h),(-h,h,-h),
                     (-h,-h,h),(h,-h,h),(h,h,h),(-h,h,h)],[],
                    [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
    mesh.update()
    obj=bpy.data.objects.new(name,mesh)
    scene.collection.objects.link(obj)
    obj.location=location
    return obj


def create(bpy,a):
    if (not bpy.app.background or bpy.data.filepath or "--factory-startup" not in sys.argv
            or "--disable-autoexec" not in sys.argv):
        raise ValueError("fresh_factory_background_required")
    scene=bpy.data.scenes.new("SyntheticPanReveal")
    if bpy.context.window is not None:
        bpy.context.window.scene=scene
    scene.frame_start,scene.frame_end=1,a.frames
    scene.render.fps=a.fps
    scene.render.fps_base=1
    scene.render.resolution_x,scene.render.resolution_y=720,1280
    scene.render.resolution_percentage=100
    data=bpy.data.cameras.new("PanCameraData"); data.type="PERSP"; data.lens=35
    cam=bpy.data.objects.new("PanCamera",data)
    scene.collection.objects.link(cam)
    cam.rotation_mode="XYZ"
    cam.rotation_euler.x=math.pi/2
    scene.camera=cam
    angle=math.radians(a.yaw_deg)
    primary=cube(bpy,scene,"PrimarySubject",(0,DISTANCE,0))
    secondary=cube(bpy,scene,"SecondarySubject",(DISTANCE*math.sin(angle),DISTANCE*math.cos(angle),0))
    for frame in range(1,a.frames+1):
        cam.rotation_euler.z=-yaw(frame,a)
        cam.keyframe_insert(data_path="rotation_euler",index=2,frame=frame)
    for key in cam.animation_data.action.fcurves[0].keyframe_points:
        key.interpolation="LINEAR"
    return scene,cam,primary,secondary


def project(scene,cam,mat):
    from mathutils import Vector
    from bpy_extras.object_utils import world_to_camera_view
    center=world_to_camera_view(scene,cam,mat.translation)
    points=[world_to_camera_view(scene,cam,mat @ Vector(p)) for p in product((-HALF,HALF),repeat=3)]
    if min(p.z for p in points)<=0:
        raise RuntimeError("marker_behind_camera")
    return [min(p.x for p in points),max(p.x for p in points),min(p.y for p in points),max(p.y for p in points)],float(center.x),float(center.y)


def inside(bounds):
    return min(bounds[0],1-bounds[1],bounds[2],1-bounds[3])>=0


def evaluate(bpy,scene,cam,primary,secondary,a):
    from mathutils import Vector
    scene.frame_set(1)
    dg=bpy.context.evaluated_depsgraph_get()
    ref=cam.evaluated_get(dg).matrix_world.translation.copy()
    marker_refs=[obj.evaluated_get(dg).matrix_world.translation.copy() for obj in (primary,secondary)]
    max_location_error=max_angle_error=max_level_error=max_lens_error=max_marker_error=0.
    centers=[[],[]]; boxes=[[],[]]; vertical_centers=[[],[]]
    for frame in range(1,a.frames+1):
        scene.frame_set(frame)
        dg=bpy.context.evaluated_depsgraph_get()
        ec=cam.evaluated_get(dg)
        matrix=ec.matrix_world
        forward=(matrix.to_quaternion() @ Vector((0,0,-1))).normalized()
        up=(matrix.to_quaternion() @ Vector((0,1,0))).normalized()
        angle=math.atan2(forward.x,forward.y)
        max_location_error=max(max_location_error,(matrix.translation-ref).length)
        max_angle_error=max(max_angle_error,abs(angle-yaw(frame,a)))
        max_level_error=max(max_level_error,abs(forward.z),(up-Vector((0,0,1))).length)
        max_lens_error=max(max_lens_error,abs(ec.data.lens-35))
        for i,obj in enumerate((primary,secondary)):
            mat=obj.evaluated_get(dg).matrix_world
            max_marker_error=max(max_marker_error,(mat.translation-marker_refs[i]).length)
            b,cx,cy=project(scene,ec,mat)
            boxes[i].append(b); centers[i].append(cx); vertical_centers[i].append(cy)
    first,last=boxes[0][0],boxes[1][-1]
    checks={"camera_location_fixed":max_location_error<=TOL,
            "yaw_profile":max_angle_error<=TOL,"pitch_roll_level":max_level_error<=TOL,
            "lens_fixed":max_lens_error<=TOL,"stationary_markers":max_marker_error<=TOL,
            "primary_initial_inside":inside(first),"secondary_initial_outside_right":boxes[1][0][0]>1,
            "secondary_final_inside":inside(last),"primary_final_outside_left":boxes[0][-1][1]<0,
            "center_motion_monotonic":all(all(y<=x+TOL for x,y in zip(c,c[1:])) for c in centers),
            "centered_endpoints":max(abs(centers[0][0]-.5),abs(centers[1][-1]-.5),
                                    abs(vertical_centers[0][0]-.5),abs(vertical_centers[1][-1]-.5))<=TOL}
    return {"checks_passed":all(checks.values()),"checks":checks,"frames":a.frames,
            "yaw_degrees":a.yaw_deg,"max_location_error":max_location_error,
            "max_yaw_error_rad":max_angle_error,"max_level_error":max_level_error,
            "max_lens_error":max_lens_error,"max_marker_error":max_marker_error,
            "primary_start_bounds":boxes[0][0],"primary_end_bounds":boxes[0][-1],
            "secondary_start_bounds":boxes[1][0],"secondary_end_bounds":boxes[1][-1],
            "primary_center_x_start_end":[centers[0][0],centers[0][-1]],
            "secondary_center_x_start_end":[centers[1][0],centers[1][-1]],
            "synthetic_projection_only":True,"render_performed":False,"project_saved":False,
            "manual_review_required":True}


def run():
    if "--" not in sys.argv:
        raise ValueError("expected_script_arguments")
    a=args_for(sys.argv[sys.argv.index("--")+1:])
    import bpy
    scene,cam,primary,secondary=create(bpy,a)
    report=evaluate(bpy,scene,cam,primary,secondary,a)
    print(PREFIX+json.dumps(report,sort_keys=True,allow_nan=False),flush=True)
    if not report["checks_passed"]:
        raise RuntimeError("pan_reveal_check_failed")


if __name__=="__main__":
    run()
