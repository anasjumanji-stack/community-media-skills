"""Synthetic fixed-location keyed pitch and evaluated vertical reveal."""
import argparse
from itertools import product
import json
import math
import sys

PREFIX="TILT_REVEAL_REPORT="
HALF=.12
DEPTH=4.
TOL=1e-5


def args_for(argv):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--tilt-deg",type=float,default=35)
    p.add_argument("--frames",type=int,default=49)
    p.add_argument("--fps",type=int,default=24)
    a=p.parse_args(argv)
    if not 32<=a.tilt_deg<=48 or not 25<=a.frames<=121 or not 12<=a.fps<=60:
        p.error("parameters outside supported bounds")
    return a


def tilt(frame,a):
    t=(frame-1)/(a.frames-1)
    return math.radians(a.tilt_deg)*t*t*(3-2*t)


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
    scene=bpy.data.scenes.new("SyntheticTiltReveal")
    if bpy.context.window is not None:
        bpy.context.window.scene=scene
    scene.frame_start,scene.frame_end=1,a.frames
    scene.render.fps=a.fps
    scene.render.fps_base=1
    scene.render.resolution_x,scene.render.resolution_y=720,1280
    scene.render.resolution_percentage=100
    data=bpy.data.cameras.new("TiltCameraData"); data.type="PERSP"; data.lens=35
    cam=bpy.data.objects.new("TiltCamera",data)
    scene.collection.objects.link(cam)
    cam.rotation_mode="XYZ"
    scene.camera=cam
    low=cube(bpy,scene,"LowMarker",(0,DEPTH,0))
    high=cube(bpy,scene,"HighMarker",(0,DEPTH,DEPTH*math.tan(math.radians(a.tilt_deg))))
    for frame in range(1,a.frames+1):
        cam.rotation_euler.x=math.pi/2+tilt(frame,a)
        cam.keyframe_insert(data_path="rotation_euler",index=0,frame=frame)
    for key in cam.animation_data.action.fcurves[0].keyframe_points:
        key.interpolation="LINEAR"
    return scene,cam,low,high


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


def evaluate(bpy,scene,cam,low,high,a):
    from mathutils import Vector
    scene.frame_set(1)
    dg=bpy.context.evaluated_depsgraph_get()
    ref=cam.evaluated_get(dg).matrix_world.translation.copy()
    marker_refs=[obj.evaluated_get(dg).matrix_world.translation.copy() for obj in (low,high)]
    max_location_error=max_pitch_error=max_yaw_roll_error=max_lens_error=max_marker_error=0.
    centers=[[],[]]; boxes=[[],[]]; horiz_centers=[[],[]]
    for frame in range(1,a.frames+1):
        scene.frame_set(frame)
        dg=bpy.context.evaluated_depsgraph_get()
        ec=cam.evaluated_get(dg)
        matrix=ec.matrix_world
        q=matrix.to_quaternion()
        forward=(q @ Vector((0,0,-1))).normalized()
        right=(q @ Vector((1,0,0))).normalized()
        pitch=math.atan2(forward.z,forward.y)
        max_location_error=max(max_location_error,(matrix.translation-ref).length)
        max_pitch_error=max(max_pitch_error,abs(pitch-tilt(frame,a)))
        max_yaw_roll_error=max(max_yaw_roll_error,abs(forward.x),(right-Vector((1,0,0))).length)
        max_lens_error=max(max_lens_error,abs(ec.data.lens-35))
        for i,obj in enumerate((low,high)):
            mat=obj.evaluated_get(dg).matrix_world
            max_marker_error=max(max_marker_error,(mat.translation-marker_refs[i]).length)
            b,cx,cy=project(scene,ec,mat)
            boxes[i].append(b); centers[i].append(cy); horiz_centers[i].append(cx)
    checks={"camera_location_fixed":max_location_error<=TOL,
            "pitch_profile":max_pitch_error<=TOL,"yaw_roll_fixed":max_yaw_roll_error<=TOL,
            "lens_fixed":max_lens_error<=TOL,"stationary_markers":max_marker_error<=TOL,
            "low_initial_inside":inside(boxes[0][0]),"high_initial_above_frame":boxes[1][0][2]>1,
            "high_final_inside":inside(boxes[1][-1]),"low_final_below_frame":boxes[0][-1][3]<0,
            "vertical_center_motion_monotonic":all(all(y<=x+TOL for x,y in zip(c,c[1:])) for c in centers),
            "centered_endpoints":max(abs(centers[0][0]-.5),abs(centers[1][-1]-.5),
                                    abs(horiz_centers[0][0]-.5),abs(horiz_centers[1][-1]-.5))<=TOL}
    return {"checks_passed":all(checks.values()),"checks":checks,"frames":a.frames,
            "tilt_degrees":a.tilt_deg,"max_location_error":max_location_error,
            "max_pitch_error_rad":max_pitch_error,"max_yaw_roll_error":max_yaw_roll_error,
            "max_lens_error":max_lens_error,"max_marker_error":max_marker_error,
            "low_start_bounds":boxes[0][0],"low_end_bounds":boxes[0][-1],
            "high_start_bounds":boxes[1][0],"high_end_bounds":boxes[1][-1],
            "low_center_y_start_end":[centers[0][0],centers[0][-1]],
            "high_center_y_start_end":[centers[1][0],centers[1][-1]],
            "synthetic_projection_only":True,"render_performed":False,"project_saved":False,
            "manual_review_required":True}


def run():
    if "--" not in sys.argv:
        raise ValueError("expected_script_arguments")
    a=args_for(sys.argv[sys.argv.index("--")+1:])
    import bpy
    scene,cam,low,high=create(bpy,a)
    report=evaluate(bpy,scene,cam,low,high,a)
    print(PREFIX+json.dumps(report,sort_keys=True,allow_nan=False),flush=True)
    if not report["checks_passed"]:
        raise RuntimeError("tilt_reveal_check_failed")


if __name__=="__main__":
    run()
