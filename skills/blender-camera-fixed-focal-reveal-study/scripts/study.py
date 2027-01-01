"""Synthetic moving foreground reveal and measured box projection overlap."""
import argparse
from itertools import product
import json
import math
import sys

PREFIX="FIXED_FOCAL_REVEAL_REPORT="
TARGET_HALF=(.25,.25,.25)
PANEL_HALF=(.62,.04,.62)
TOL=1e-5


def args_for(argv):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--frames",type=int,default=49)
    p.add_argument("--fps",type=int,default=24)
    p.add_argument("--travel",type=float,default=1.6)
    a=p.parse_args(argv)
    if not 25<=a.frames<=121 or not 12<=a.fps<=60 or not 1.3<=a.travel<=2.5:
        p.error("parameters outside supported bounds")
    return a


def position(frame,a):
    t=(frame-1)/(a.frames-1)
    return a.travel*t*t*(3-2*t)


def coverage(target,foreground):
    """Projected AABB intersection fraction relative to target rectangle."""
    left,right,bottom,top=target
    width=max(0.,min(right,foreground[1])-max(left,foreground[0]))
    height=max(0.,min(top,foreground[3])-max(bottom,foreground[2]))
    area=(right-left)*(top-bottom)
    if area<=0:
        raise ValueError("degenerate_target_projection")
    return min(1.,max(0.,width*height/area))


def box(bpy,scene,name,loc,half):
    x,y,z=half
    mesh=bpy.data.meshes.new(name+"Mesh")
    mesh.from_pydata([(-x,-y,-z),(x,-y,-z),(x,y,-z),(-x,y,-z),
                     (-x,-y,z),(x,-y,z),(x,y,z),(-x,y,z)],[],
                    [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
    mesh.update()
    obj=bpy.data.objects.new(name,mesh)
    scene.collection.objects.link(obj)
    obj.location=loc
    return obj


def create(bpy,a):
    if (not bpy.app.background or bpy.data.filepath or "--factory-startup" not in sys.argv
            or "--disable-autoexec" not in sys.argv):
        raise ValueError("fresh_factory_background_required")
    scene=bpy.data.scenes.new("SyntheticForegroundReveal")
    if bpy.context.window is not None:
        bpy.context.window.scene=scene
    scene.frame_start,scene.frame_end=1,a.frames
    scene.render.fps=a.fps
    scene.render.fps_base=1
    scene.render.resolution_x,scene.render.resolution_y=720,1280
    scene.render.resolution_percentage=100
    cd=bpy.data.cameras.new("FixedRevealCameraData"); cd.type="PERSP"; cd.lens=35
    cam=bpy.data.objects.new("FixedRevealCamera",cd)
    scene.collection.objects.link(cam)
    cam.rotation_euler=(math.pi/2,0,0)
    scene.camera=cam
    target=box(bpy,scene,"StationaryTarget",(0,6,0),TARGET_HALF)
    panel=box(bpy,scene,"MovingForegroundPanel",(0,3,0),PANEL_HALF)
    for frame in range(1,a.frames+1):
        panel.location.x=position(frame,a)
        panel.keyframe_insert(data_path="location",index=0,frame=frame)
    for key in panel.animation_data.action.fcurves[0].keyframe_points:
        key.interpolation="LINEAR"
    return scene,cam,target,panel


def projection(scene,cam,mat,half):
    from mathutils import Vector
    from bpy_extras.object_utils import world_to_camera_view
    points=[world_to_camera_view(scene,cam,mat @ Vector((sx*half[0],sy*half[1],sz*half[2])))
            for sx,sy,sz in product((-1,1),repeat=3)]
    if min(p.z for p in points)<=0:
        raise RuntimeError("near_plane_proxy_behind_camera")
    return [min(p.x for p in points),max(p.x for p in points),min(p.y for p in points),max(p.y for p in points)],min(p.z for p in points),max(p.z for p in points)


def evaluate(bpy,scene,cam,target,panel,a):
    scene.frame_set(1)
    dg=bpy.context.evaluated_depsgraph_get()
    ref=cam.evaluated_get(dg).matrix_world.copy()
    target_ref=target.evaluated_get(dg).matrix_world.copy()
    max_camera_error=max_target_error=max_lens_error=max_panel_error=0.
    minimum_depth_separation=float("inf")
    min_target_margin=1.
    covers=[]; target_bounds=[]; panel_bounds=[]
    for frame in range(1,a.frames+1):
        scene.frame_set(frame)
        dg=bpy.context.evaluated_depsgraph_get()
        ec=cam.evaluated_get(dg)
        tm=target.evaluated_get(dg).matrix_world
        pm=panel.evaluated_get(dg).matrix_world
        cm=ec.matrix_world
        max_camera_error=max(max_camera_error,*(abs(cm[i][j]-ref[i][j]) for i in range(4) for j in range(4)))
        max_target_error=max(max_target_error,*(abs(tm[i][j]-target_ref[i][j]) for i in range(4) for j in range(4)))
        max_lens_error=max(max_lens_error,abs(ec.data.lens-35))
        p=pm.translation
        max_panel_error=max(max_panel_error,abs(p.x-position(frame,a)),abs(p.y-3),abs(p.z))
        tb,tn,tf=projection(scene,ec,tm,TARGET_HALF)
        pb,pn,pf=projection(scene,ec,pm,PANEL_HALF)
        minimum_depth_separation=min(minimum_depth_separation,tn-pf)
        min_target_margin=min(min_target_margin,tb[0],1-tb[1],tb[2],1-tb[3])
        covers.append(coverage(tb,pb));target_bounds.append(tb);panel_bounds.append(pb)
    checks={"camera_transform_fixed":max_camera_error<=TOL,"lens_fixed":max_lens_error<=TOL,
            "target_transform_fixed":max_target_error<=TOL,"moving_foreground_profile":max_panel_error<=TOL,
            "foreground_depth_before_target":minimum_depth_separation>0,
            "target_in_frame":min_target_margin>=0,
            "full_initial_rectangle_coverage":abs(covers[0]-1)<=TOL,
            "zero_final_rectangle_coverage":covers[-1]<=TOL,
            "coverage_nonincreasing":all(y<=x+TOL for x,y in zip(covers,covers[1:]))}
    return {"checks_passed":all(checks.values()),"checks":checks,"frames":a.frames,
            "max_camera_error":max_camera_error,"max_target_error":max_target_error,
            "max_lens_error":max_lens_error,"max_panel_error":max_panel_error,
            "minimum_depth_separation":minimum_depth_separation,"minimum_target_frame_margin":min_target_margin,
            "target_start_bounds":target_bounds[0],"target_end_bounds":target_bounds[-1],
            "panel_start_bounds":panel_bounds[0],"panel_end_bounds":panel_bounds[-1],
            "initial_coverage_proxy":covers[0],"midpoint_coverage_proxy":covers[len(covers)//2],
            "final_coverage_proxy":covers[-1],"projected_rectangle_proxy_only":True,
            "rendered_visibility_verified":False,"render_performed":False,"project_saved":False,
            "manual_review_required":True}


def run():
    if "--" not in sys.argv:
        raise ValueError("expected_script_arguments")
    a=args_for(sys.argv[sys.argv.index("--")+1:])
    import bpy
    scene,cam,target,panel=create(bpy,a)
    report=evaluate(bpy,scene,cam,target,panel,a)
    print(PREFIX+json.dumps(report,sort_keys=True,allow_nan=False),flush=True)
    if not report["checks_passed"]:
        raise RuntimeError("fixed_focal_reveal_failed")


if __name__=="__main__":
    run()
