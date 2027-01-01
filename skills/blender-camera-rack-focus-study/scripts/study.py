"""Synthetic fixed-camera animated focus distance with evaluated readback."""
import argparse
import json
import math
import sys

PREFIX="RACK_FOCUS_REPORT="
TOL=1e-5


def args_for(argv):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--near",type=float,default=3)
    p.add_argument("--far",type=float,default=7)
    p.add_argument("--frames",type=int,default=49)
    p.add_argument("--fps",type=int,default=24)
    p.add_argument("--fstop",type=float,default=2.8)
    a=p.parse_args(argv)
    if not (1<=a.near<=5 and 2<=a.far<=12 and a.far-a.near>=.5 and
            25<=a.frames<=121 and 12<=a.fps<=60 and 1<=a.fstop<=16):
        p.error("parameters outside supported bounds")
    return a


def focus_distance(frame,a):
    t=(frame-1)/(a.frames-1)
    return a.near+(a.far-a.near)*t*t*(3-2*t)


def cube(bpy,scene,name,location):
    h=.15
    mesh=bpy.data.meshes.new(name+"Mesh")
    mesh.from_pydata([(-h,-h,-h),(h,-h,-h),(h,h,-h),(-h,h,-h),
                     (-h,-h,h),(h,-h,h),(h,h,h),(-h,h,h)],[],
                    [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
    mesh.update()
    obj=bpy.data.objects.new(name,mesh)
    scene.collection.objects.link(obj)
    obj.location=location
    # Distinct synthetic marker names and display colors; no external asset.
    obj.color=(.9,.4,.1,1) if name=="NearMarker" else (.1,.5,.9,1)
    return obj


def create(bpy,a):
    if (not bpy.app.background or bpy.data.filepath or "--factory-startup" not in sys.argv
            or "--disable-autoexec" not in sys.argv):
        raise ValueError("fresh_factory_background_required")
    scene=bpy.data.scenes.new("SyntheticRackFocus")
    if bpy.context.window is not None:
        bpy.context.window.scene=scene
    scene.frame_start,scene.frame_end=1,a.frames
    scene.render.fps=a.fps
    scene.render.fps_base=1
    data=bpy.data.cameras.new("FixedFocusCameraData")
    data.type="PERSP"
    data.lens=35
    data.dof.use_dof=True
    data.dof.aperture_fstop=a.fstop
    camera=bpy.data.objects.new("FixedFocusCamera",data)
    scene.collection.objects.link(camera)
    camera.rotation_euler=(math.pi/2,0,0)
    scene.camera=camera
    near=cube(bpy,scene,"NearMarker",(-.35,a.near,0))
    far=cube(bpy,scene,"FarMarker",(.45,a.far,0))
    for frame in range(1,a.frames+1):
        data.dof.focus_distance=focus_distance(frame,a)
        data.keyframe_insert(data_path="dof.focus_distance",frame=frame)
    curve=data.animation_data.action.fcurves[0]
    for key in curve.keyframe_points:
        key.interpolation="LINEAR"
    return scene,camera,near,far,curve


def evaluate(bpy,scene,camera,near,far,curve,a):
    scene.frame_set(1)
    dg=bpy.context.evaluated_depsgraph_get()
    original=camera.evaluated_get(dg).matrix_world.copy()
    original_targets=[obj.evaluated_get(dg).matrix_world.translation.copy() for obj in (near,far)]
    max_camera_error=max_target_error=max_optics_error=max_focus_error=0.
    dof_enabled=True
    focus_values=[]
    depths=[]
    for frame in range(1,a.frames+1):
        scene.frame_set(frame)
        dg=bpy.context.evaluated_depsgraph_get()
        ec=camera.evaluated_get(dg)
        matrix=ec.matrix_world
        inv=matrix.inverted()
        targets=[obj.evaluated_get(dg).matrix_world.translation.copy() for obj in (near,far)]
        axial=[float(-(inv @ target).z) for target in targets]
        depths.append(axial)
        focus=float(ec.data.dof.focus_distance)
        focus_values.append(focus)
        dof_enabled=dof_enabled and ec.data.dof.use_dof
        max_camera_error=max(max_camera_error,*(abs(matrix[i][j]-original[i][j]) for i in range(4) for j in range(4)))
        max_target_error=max(max_target_error,*(float((x-y).length) for x,y in zip(targets,original_targets)))
        max_focus_error=max(max_focus_error,abs(focus-focus_distance(frame,a)))
        max_optics_error=max(max_optics_error,abs(ec.data.lens-35),abs(ec.data.dof.aperture_fstop-a.fstop))
    near_error=abs(focus_values[0]-depths[0][0])
    far_error=abs(focus_values[-1]-depths[-1][1])
    checks={"dof_enabled":bool(dof_enabled),"camera_fixed":max_camera_error<=TOL,
            "targets_fixed":max_target_error<=TOL,"fixed_lens_and_aperture":max_optics_error<=TOL,
            "first_focus_matches_near_depth":near_error<=TOL,"last_focus_matches_far_depth":far_error<=TOL,
            "focus_profile":max_focus_error<=TOL,"monotonic_shift":all(y>=x-TOL for x,y in zip(focus_values,focus_values[1:])),
            "focus_actually_changes":focus_values[-1]-focus_values[0]>=.5-TOL,
            "focus_key_count":len(curve.keyframe_points)==a.frames}
    return {"checks_passed":all(checks.values()),"checks":checks,"frames":a.frames,"fps":a.fps,
            "near_marker_axial_depth":depths[0][0],"far_marker_axial_depth":depths[-1][1],
            "initial_focus_distance":focus_values[0],"final_focus_distance":focus_values[-1],
            "focus_shift":focus_values[-1]-focus_values[0],"near_focus_error":near_error,"far_focus_error":far_error,
            "max_camera_transform_error":max_camera_error,"max_target_error":max_target_error,
            "max_optics_error":max_optics_error,"max_focus_profile_error":max_focus_error,
            "synthetic_camera_settings_only":True,"actual_blur_verified":False,"render_performed":False,
            "project_saved":False,"manual_review_required":True}


def run():
    if "--" not in sys.argv:
        raise ValueError("expected_script_arguments")
    a=args_for(sys.argv[sys.argv.index("--")+1:])
    import bpy
    scene,camera,near,far,curve=create(bpy,a)
    report=evaluate(bpy,scene,camera,near,far,curve,a)
    print(PREFIX+json.dumps(report,sort_keys=True,allow_nan=False),flush=True)
    if not report["checks_passed"]:
        raise RuntimeError("rack_focus_study_check_failed")


if __name__=="__main__":
    run()
