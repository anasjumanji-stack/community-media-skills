"""Synthetic two-sided accordion curtain with evaluated hinge continuity."""
import argparse
import json
import math
import sys

PREFIX="CURTAIN_PART_REPORT="
SIDE=1.5
HEIGHT=1.7
TOL=1e-5


def args_for(argv):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--frames",type=int,default=49)
    p.add_argument("--fold-deg",type=float,default=65)
    p.add_argument("--segments",type=int,default=5)
    a=p.parse_args(argv)
    if not 25<=a.frames<=121 or not 45<=a.fold_deg<=75 or not 3<=a.segments<=8:
        p.error("parameters outside supported bounds")
    return a


def fold(frame,frames,amplitude,side):
    t=(frame-1)/(frames-1)
    delay=.12 if side else 0
    u=max(0,min(1,(t-delay)/(1-delay)))
    return math.radians(amplitude)*u*u*(3-2*u)


def mesh_obj(bpy,scene,name,vertices,faces):
    mesh=bpy.data.meshes.new(name+"Mesh")
    mesh.from_pydata(vertices,[],faces)
    mesh.update()
    obj=bpy.data.objects.new(name,mesh)
    scene.collection.objects.link(obj)
    return obj


def create(bpy,a):
    if (not bpy.app.background or bpy.data.filepath or "--factory-startup" not in sys.argv
            or "--disable-autoexec" not in sys.argv):
        raise ValueError("fresh_factory_background_required")
    scene=bpy.data.scenes.new("SyntheticCurtainPart")
    if bpy.context.window is not None:
        bpy.context.window.scene=scene
    scene.frame_start,scene.frame_end=1,a.frames
    scene.render.fps=24; scene.render.fps_base=1
    cam=bpy.data.objects.new("FixedStageCamera",bpy.data.cameras.new("FixedStageCameraData"))
    scene.collection.objects.link(cam); cam.location=(0,-5,1.1); cam.rotation_euler=(math.pi/2,0,0)
    cam.data.lens=35
    scene.camera=cam
    mesh_obj(bpy,scene,"StageFloor",[(-2,-1,0),(2,-1,0),(2,2,0),(-2,2,0)],[(0,1,2,3)])
    marker=mesh_obj(bpy,scene,"StageMarker",[(-.25,0,0),(.25,0,0),(.25,0,.5),(-.25,0,.5)],[(0,1,2,3)])
    marker.location=(0,1,0)
    L=SIDE/a.segments
    chains=[]
    for side in (0,1):
        chain=[]
        for i in range(a.segments):
            obj=mesh_obj(bpy,scene,f"Curtain{side}Segment{i}",[(0,0,0),(L,0,0),(L,0,-HEIGHT),(0,0,-HEIGHT)],[(0,1,2,3)])
            if i:
                obj.parent=chain[-1];obj.location=(L,0,0)
            else:
                obj.location=(-SIDE if side==0 else SIDE,0,HEIGHT)
            chain.append(obj)
        chains.append(chain)
    for frame in range(1,a.frames+1):
        for side,chain in enumerate(chains):
            theta=fold(frame,a.frames,a.fold_deg,side)
            for i,obj in enumerate(chain):
                # Absolute segment orientation alternates +theta/-theta, mirrored root base.
                ang=(math.pi if side else 0)+theta if i==0 else (2*theta if i%2==0 else -2*theta)
                obj.rotation_euler.z=ang
                obj.keyframe_insert(data_path="rotation_euler",index=2,frame=frame)
    for chain in chains:
        for obj in chain:
            for key in obj.animation_data.action.fcurves[0].keyframe_points:
                key.interpolation="LINEAR"
    return scene,cam,chains


def evaluate(bpy,scene,cam,chains,a):
    from mathutils import Vector
    scene.frame_set(1)
    ref=cam.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world.copy()
    L=SIDE/a.segments
    max_top_gap=max_hem_gap=max_anchor_error=max_camera_error=max_lens_error=max_gap_error=0.
    gaps=[]
    for frame in range(1,a.frames+1):
        scene.frame_set(frame);dg=bpy.context.evaluated_depsgraph_get()
        ec=cam.evaluated_get(dg);cm=ec.matrix_world
        max_camera_error=max(max_camera_error,*(abs(cm[i][j]-ref[i][j]) for i in range(4) for j in range(4)))
        max_lens_error=max(max_lens_error,abs(ec.data.lens-35))
        tips=[]
        for side,chain in enumerate(chains):
            mats=[obj.evaluated_get(dg).matrix_world.copy() for obj in chain]
            anchor=Vector((-SIDE if side==0 else SIDE,0,HEIGHT))
            max_anchor_error=max(max_anchor_error,(mats[0].translation-anchor).length)
            for i in range(len(chain)-1):
                max_top_gap=max(max_top_gap,(mats[i] @ Vector((L,0,0))-mats[i+1] @ Vector((0,0,0))).length)
                max_hem_gap=max(max_hem_gap,(mats[i] @ Vector((L,0,-HEIGHT))-mats[i+1] @ Vector((0,0,-HEIGHT))).length)
            tips.append((mats[-1] @ Vector((L,0,0))).x)
        gap=tips[1]-tips[0]
        expected=2*SIDE-SIDE*(math.cos(fold(frame,a.frames,a.fold_deg,0))+math.cos(fold(frame,a.frames,a.fold_deg,1)))
        gaps.append(gap);max_gap_error=max(max_gap_error,abs(gap-expected))
    checks={"outer_anchors_fixed":max_anchor_error<=TOL,"top_hinges_attached":max_top_gap<=TOL,
            "bottom_hem_hinges_attached":max_hem_gap<=TOL,"camera_fixed":max_camera_error<=TOL and max_lens_error<=TOL,
            "opening_matches_profile":max_gap_error<=TOL,"initial_closed":abs(gaps[0])<=TOL,
            "monotonic_opening":all(y>=x-TOL for x,y in zip(gaps,gaps[1:])),
            "final_gap":gaps[-1]>=.8}
    return {"checks_passed":all(checks.values()),"checks":checks,"frames":a.frames,
            "initial_central_gap":gaps[0],"midpoint_central_gap":gaps[len(gaps)//2],"final_central_gap":gaps[-1],
            "max_top_hinge_gap":max_top_gap,"max_bottom_hem_gap":max_hem_gap,
            "max_anchor_error":max_anchor_error,"max_camera_error":max_camera_error,"max_lens_error":max_lens_error,
            "max_gap_profile_error":max_gap_error,"cloth_physics_verified":False,"rendered_visibility_verified":False,
            "render_performed":False,"project_saved":False,"manual_review_required":True}


def run():
    if "--" not in sys.argv:
        raise ValueError("expected_script_arguments")
    a=args_for(sys.argv[sys.argv.index("--")+1:])
    import bpy
    scene,cam,chains=create(bpy,a)
    report=evaluate(bpy,scene,cam,chains,a)
    print(PREFIX+json.dumps(report,sort_keys=True,allow_nan=False),flush=True)
    if not report["checks_passed"]:
        raise RuntimeError("curtain_part_check_failed")


if __name__=="__main__":
    run()
