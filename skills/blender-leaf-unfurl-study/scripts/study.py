"""Synthetic segmented leaf unfolding with actual world-space evaluation."""
import argparse
import json
import math
import sys

PREFIX="LEAF_UNFURL_REPORT="
TOL=1e-5


def args_for(argv):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--segments",type=int,default=5)
    parser.add_argument("--length",type=float,default=.4)
    parser.add_argument("--curl-deg",type=float,default=30)
    parser.add_argument("--frames",type=int,default=49)
    parser.add_argument("--fps",type=int,default=24)
    a=parser.parse_args(argv)
    if not (3<=a.segments<=8 and .15<=a.length<=1 and 15<=a.curl_deg<=40 and
            25<=a.frames<=121 and 12<=a.fps<=60):
        parser.error("settings outside supported bounds")
    return a


def expected_angle(frame,a):
    t=(frame-1)/(a.frames-1)
    return math.radians(a.curl_deg)*(1-t*t*(3-2*t))


def create(bpy,a):
    if (not bpy.app.background or bpy.data.filepath or "--factory-startup" not in sys.argv
            or "--disable-autoexec" not in sys.argv):
        raise ValueError("fresh_factory_background_required")
    scene=bpy.data.scenes.new("SyntheticLeafUnfurl")
    if bpy.context.window is not None:
        bpy.context.window.scene=scene
    scene.frame_start,scene.frame_end=1,a.frames
    scene.render.fps=a.fps
    chain=[]
    for i in range(a.segments):
        width=a.length*(.20+.3*math.sin(math.pi*(i+1)/(a.segments+1)))
        mesh=bpy.data.meshes.new(f"LeafSegmentMesh{i}")
        mesh.from_pydata([(0,0,0),(a.length/2,-width,0),(a.length,0,0),
                         (a.length/2,width,0),(a.length/2,0,0)],[],
                        [(0,1,4),(1,2,4),(2,3,4),(3,0,4)])
        mesh.update()
        obj=bpy.data.objects.new(f"LeafSegment{i}",mesh)
        scene.collection.objects.link(obj)
        if i:
            obj.parent=chain[-1]
            obj.location=(a.length,0,0)
        else:
            obj.location=(.2,0,1)
        chain.append(obj)
    for frame in range(1,a.frames+1):
        for child in chain[1:]:
            child.rotation_euler.y=expected_angle(frame,a)
            child.keyframe_insert(data_path="rotation_euler",index=1,frame=frame)
    for child in chain[1:]:
        for key in child.animation_data.action.fcurves[0].keyframe_points:
            key.interpolation="LINEAR"
    return scene,chain


def wrapped_difference(a,b):
    return abs(math.atan2(math.sin(a-b),math.cos(a-b)))


def evaluate(bpy,scene,chain,a):
    from mathutils import Vector
    root=chain[0].location.copy()
    hinge_error=length_error=root_error=angle_error=0.
    initial_reach=final_reach=None
    initial_tip=final_tip=None
    for frame in range(1,a.frames+1):
        scene.frame_set(frame)
        dg=bpy.context.evaluated_depsgraph_get()
        mats=[obj.evaluated_get(dg).matrix_world.copy() for obj in chain]
        origins=[mat.translation for mat in mats]
        ends=[mat @ Vector((a.length,0,0)) for mat in mats]
        root_error=max(root_error,(origins[0]-root).length)
        directions=[]
        for origin,end in zip(origins,ends):
            v=end-origin
            length_error=max(length_error,abs(v.length-a.length))
            directions.append(math.atan2(-v.z,v.x))
        for i in range(1,len(chain)):
            hinge_error=max(hinge_error,(ends[i-1]-origins[i]).length)
            angle_error=max(angle_error,wrapped_difference(directions[i]-directions[i-1],expected_angle(frame,a)))
        if frame==1:
            initial_tip=ends[-1]-root
            initial_reach=initial_tip.length
        if frame==a.frames:
            final_tip=ends[-1]-root
            final_reach=final_tip.length
    straight_error=(final_tip-Vector((a.segments*a.length,0,0))).length
    checks={"hinge_continuity":hinge_error<=TOL,"constant_segment_length":length_error<=TOL,
            "stationary_root":root_error<=TOL,"local_angle_profile":angle_error<=TOL,
            "final_straight_tip":straight_error<=TOL,"reach_increased":final_reach>initial_reach+TOL}
    return {"checks_passed":all(checks.values()),"checks":checks,"frames":a.frames,
            "segments":a.segments,"max_hinge_gap":hinge_error,"max_segment_length_error":length_error,
            "max_root_error":root_error,"max_local_angle_error_rad":angle_error,
            "initial_tip_reach":float(initial_reach),"final_tip_reach":float(final_reach),
            "final_straight_tip_error":straight_error,"synthetic_geometry_only":True,
            "surface_continuity_verified":False,"collision_verified":False,
            "project_saved":False,"render_performed":False,"manual_review_required":True}


def run():
    if "--" not in sys.argv:
        raise ValueError("expected_script_arguments")
    a=args_for(sys.argv[sys.argv.index("--")+1:])
    import bpy
    scene,chain=create(bpy,a)
    data=evaluate(bpy,scene,chain,a)
    print(PREFIX+json.dumps(data,sort_keys=True,allow_nan=False),flush=True)
    if not data["checks_passed"]:
        raise RuntimeError("leaf_unfurl_check_failed")


if __name__=="__main__":
    run()
