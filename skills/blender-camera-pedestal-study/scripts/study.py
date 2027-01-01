"""Synthetic vertical camera reveal and actual projection evaluation."""
import argparse
from itertools import product
import json
import math
import sys

PREFIX="CAMERA_PEDESTAL_REPORT="
TOL=1e-5
HALF=.12
DEPTH=4.
START_Z=.6


def args_for(argv):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--frames",type=int,default=49)
    p.add_argument("--fps",type=int,default=24)
    p.add_argument("--rise",type=float,default=1.2)
    a=p.parse_args(argv)
    if not 25<=a.frames<=121 or not 12<=a.fps<=60 or not .7<=a.rise<=1.5:
        p.error("parameters outside supported bounds")
    return a


def z_position(frame,a):
    t=(frame-1)/(a.frames-1)
    return START_Z+a.rise*t*t*(3-2*t)


def cube(bpy,scene,name,location,half):
    h=half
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
    from mathutils import Vector
    from bpy_extras.object_utils import world_to_camera_view
    if (not bpy.app.background or bpy.data.filepath or "--factory-startup" not in sys.argv
            or "--disable-autoexec" not in sys.argv):
        raise ValueError("fresh_factory_background_required")
    scene=bpy.data.scenes.new("SyntheticCameraPedestal")
    if bpy.context.window is not None:
        bpy.context.window.scene=scene
    scene.frame_start,scene.frame_end=1,a.frames
    scene.render.fps=a.fps
    scene.render.resolution_x,scene.render.resolution_y=720,1280
    scene.render.resolution_percentage=100
    data=bpy.data.cameras.new("FixedDirectionCameraData")
    data.type="PERSP"; data.lens=35
    cam=bpy.data.objects.new("PedestalCamera",data)
    scene.collection.objects.link(cam)
    cam.location=(0,-DEPTH,START_Z)
    cam.rotation_euler=(math.pi/2,0,0)
    scene.camera=cam
    scene.frame_set(1)
    bpy.context.view_layer.update()
    # Compute initial top world height at target plane using actual camera projection.
    ec=cam.evaluated_get(bpy.context.evaluated_depsgraph_get())
    q0=world_to_camera_view(scene,ec,Vector((0,0,START_Z))).y
    q1=world_to_camera_view(scene,ec,Vector((0,0,START_Z+1))).y
    top_z=START_Z+(1-q0)/(q1-q0)
    subject=cube(bpy,scene,"PrimarySubject",(0,0,START_Z+a.rise*.5),.2)
    marker=cube(bpy,scene,"HigherRevealMarker",(0,0,top_z+a.rise*.5),HALF)
    for frame in range(1,a.frames+1):
        cam.location.z=z_position(frame,a)
        cam.keyframe_insert(data_path="location",index=2,frame=frame)
    for key in cam.animation_data.action.fcurves[0].keyframe_points:
        key.interpolation="LINEAR"
    return scene,cam,subject,marker


def projected_bounds(scene,cam,mat,half):
    from mathutils import Vector
    from bpy_extras.object_utils import world_to_camera_view
    coords=[world_to_camera_view(scene,cam,mat @ Vector(p)) for p in product((-half,half),repeat=3)]
    return [min(v.x for v in coords),max(v.x for v in coords),
            min(v.y for v in coords),max(v.y for v in coords)],min(v.z for v in coords)


def evaluate(bpy,scene,cam,subject,marker,a):
    scene.frame_set(1)
    dg=bpy.context.evaluated_depsgraph_get()
    ref=cam.evaluated_get(dg).matrix_world.copy()
    subject_ref=subject.evaluated_get(dg).matrix_world.translation.copy()
    marker_ref=marker.evaluated_get(dg).matrix_world.translation.copy()
    min_margin=1.
    max_pose_error=max_z_error=max_target_error=max_lens_error=0.
    marker_start=marker_end=None
    heights=[]
    for frame in range(1,a.frames+1):
        scene.frame_set(frame)
        dg=bpy.context.evaluated_depsgraph_get()
        ec=cam.evaluated_get(dg)
        mat=ec.matrix_world
        max_pose_error=max(max_pose_error,*(abs(mat[i][j]-ref[i][j]) for i in range(4) for j in range(4) if (i,j)!=(2,3)))
        heights.append(float(mat.translation.z))
        max_z_error=max(max_z_error,abs(mat.translation.z-z_position(frame,a)))
        max_lens_error=max(max_lens_error,abs(ec.data.lens-35))
        es=subject.evaluated_get(dg).matrix_world
        em=marker.evaluated_get(dg).matrix_world
        max_target_error=max(max_target_error,(es.translation-subject_ref).length,(em.translation-marker_ref).length)
        bounds,depth=projected_bounds(scene,ec,es,.2)
        if depth<=0:
            min_margin=-1
        else:
            left,right,bottom,top=bounds
            min_margin=min(min_margin,left,1-right,bottom,1-top)
        marker_box,_=projected_bounds(scene,ec,em,HALF)
        if frame==1: marker_start=marker_box
        if frame==a.frames: marker_end=marker_box
    checks={"fixed_horizontal_pose_rotation":max_pose_error<=TOL,"vertical_profile":max_z_error<=TOL,
            "actual_rise":abs(heights[-1]-heights[0]-a.rise)<=TOL,
            "monotonic_rise":all(y>=x-TOL for x,y in zip(heights,heights[1:])),
            "stationary_markers":max_target_error<=TOL,"fixed_lens":max_lens_error<=TOL,
            "primary_inside_frame":min_margin>=0,"higher_marker_above_initial_frame":marker_start[2]>1,
            "higher_marker_fully_inside_final_frame":min(marker_end[0],1-marker_end[1],marker_end[2],1-marker_end[3])>=0}
    return {"checks_passed":all(checks.values()),"checks":checks,"frames":a.frames,
            "vertical_rise":heights[-1]-heights[0],"max_fixed_pose_error":max_pose_error,
            "max_vertical_error":max_z_error,"max_target_error":max_target_error,"max_lens_error":max_lens_error,
            "primary_min_frame_margin":min_margin,"higher_marker_start_bounds":marker_start,
            "higher_marker_end_bounds":marker_end,"synthetic_projection_only":True,
            "render_performed":False,"project_saved":False,"manual_review_required":True}


def run():
    if "--" not in sys.argv:
        raise ValueError("expected_script_arguments")
    a=args_for(sys.argv[sys.argv.index("--")+1:])
    import bpy
    scene,cam,subject,marker=create(bpy,a)
    report=evaluate(bpy,scene,cam,subject,marker,a)
    print(PREFIX+json.dumps(report,sort_keys=True,allow_nan=False),flush=True)
    if not report["checks_passed"]:
        raise RuntimeError("pedestal_check_failed")


if __name__=="__main__":
    run()
