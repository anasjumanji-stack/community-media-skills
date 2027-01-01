"""Synthetic rigid hinged-door study with actual sampled transforms."""
import argparse
import json
import math
import sys

PREFIX="DOOR_STUDY_REPORT="
TOL=1e-5


def args_for(argv):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--width",type=float,default=1)
    parser.add_argument("--height",type=float,default=2)
    parser.add_argument("--angle-deg",type=float,default=90)
    parser.add_argument("--move-frames",type=int,default=24)
    parser.add_argument("--hold-frames",type=int,default=12)
    a=parser.parse_args(argv)
    if not (.3<=a.width<=3 and .5<=a.height<=4 and 15<=a.angle_deg<=110 and
            12<=a.move_frames<=90 and 2<=a.hold_frames<=90):
        parser.error("settings outside supported bounds")
    return a


def angle(frame,a):
    t=frame-1
    if t<=a.move_frames:
        u=t/a.move_frames
    elif t<=a.move_frames+a.hold_frames:
        u=1.
    else:
        u=1-(t-a.move_frames-a.hold_frames)/a.move_frames
    return math.radians(a.angle_deg)*u*u*(3-2*u)


def create(bpy,a):
    if (not bpy.app.background or bpy.data.filepath or "--factory-startup" not in sys.argv
            or "--disable-autoexec" not in sys.argv):
        raise ValueError("fresh_factory_background_required")
    scene=bpy.data.scenes.new("SyntheticDoorStudy")
    if bpy.context.window is not None:
        bpy.context.window.scene=scene
    scene.frame_start,scene.frame_end=1,1+2*a.move_frames+a.hold_frames
    scene.render.fps=24
    pivot=bpy.data.objects.new("HingePivot",None)
    scene.collection.objects.link(pivot)
    pivot.location=(.5,-.4,0)
    t=.035
    w,h=a.width,a.height
    mesh=bpy.data.meshes.new("SlabMesh")
    mesh.from_pydata([(0,-t,0),(w,-t,0),(w,t,0),(0,t,0),
                     (0,-t,h),(w,-t,h),(w,t,h),(0,t,h)],[],
                    [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
    mesh.update()
    slab=bpy.data.objects.new("DoorSlab",mesh)
    scene.collection.objects.link(slab)
    slab.parent=pivot
    for frame in range(1,scene.frame_end+1):
        pivot.rotation_euler.z=angle(frame,a)
        pivot.keyframe_insert(data_path="rotation_euler",index=2,frame=frame)
    for key in pivot.animation_data.action.fcurves[0].keyframe_points:
        key.interpolation="LINEAR"
    return scene,pivot,slab


def evaluate(bpy,scene,pivot,slab,a):
    from mathutils import Vector
    origin=pivot.location.copy()
    hinge_error=radius_error=angle_error=hold_error=0.
    angles=[]
    for frame in range(1,scene.frame_end+1):
        scene.frame_set(frame)
        mat=slab.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world
        for z in (0,a.height):
            contact=mat @ Vector((0,0,z))
            hinge_error=max(hinge_error,(contact-(origin+Vector((0,0,z)))).length)
        outer=mat @ Vector((a.width,0,a.height/2))
        offset=outer-origin-Vector((0,0,a.height/2))
        radius_error=max(radius_error,abs(offset.length-a.width))
        measured=math.atan2(offset.y,offset.x)
        angles.append(measured)
        angle_error=max(angle_error,abs(measured-angle(frame,a)))
        if 1+a.move_frames<=frame<=1+a.move_frames+a.hold_frames:
            hold_error=max(hold_error,abs(measured-math.radians(a.angle_deg)))
    closure=abs(angles[-1]-angles[0])
    checks={"stationary_hinge":hinge_error<=TOL,"constant_outer_radius":radius_error<=TOL,
            "angle_profile":angle_error<=TOL,"hold":hold_error<=TOL,"closure":closure<=TOL}
    return {"checks_passed":all(checks.values()),"checks":checks,"frames":scene.frame_end,
            "max_hinge_error":hinge_error,"max_outer_radius_error":radius_error,
            "max_angle_error_rad":angle_error,"max_hold_error_rad":hold_error,
            "closure_error_rad":closure,"maximum_open_angle_deg":math.degrees(max(angles)),
            "synthetic_geometry_only":True,"collision_verified":False,
            "project_saved":False,"render_performed":False,"manual_review_required":True}


def run():
    if "--" not in sys.argv:
        raise ValueError("expected_script_arguments")
    a=args_for(sys.argv[sys.argv.index("--")+1:])
    import bpy
    scene,pivot,slab=create(bpy,a)
    data=evaluate(bpy,scene,pivot,slab,a)
    print(PREFIX+json.dumps(data,sort_keys=True,allow_nan=False),flush=True)
    if not data["checks_passed"]:
        raise RuntimeError("door_study_check_failed")


if __name__=="__main__":
    run()
