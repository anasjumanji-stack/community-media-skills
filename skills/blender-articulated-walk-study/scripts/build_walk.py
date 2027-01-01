#!/usr/bin/env python3
"""Author a two-leg kinematic walking study in a fresh synthetic Blender scene."""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector

SCENE_NAME = "Articulated_Walk_Study"
THIGH = SHIN = .72
HIP_HEIGHT = 1.22
ANKLE_HEIGHT = .12
LANE = .24
FPS = 24
LEGS = ("left", "right")


def validate(steps, step_length, lift, frames_per_step):
    if type(steps) is not int or not 2 <= steps <= 16:
        raise ValueError("steps must be an integer in [2,16]")
    if not math.isfinite(step_length) or not .15 <= step_length <= .60:
        raise ValueError("step-length must be finite in [.15,.60]")
    if not math.isfinite(lift) or not .04 <= lift <= .23:
        raise ValueError("lift must be finite in [.04,.23]")
    if type(frames_per_step) is not int or not 8 <= frames_per_step <= 48:
        raise ValueError("frames-per-step must be an integer in [8,48]")


def contact_pose(index, steps, stride, lift, frames_per_step):
    """Grounded target equations at integer frame offset, beginning at index 0."""
    total = steps * frames_per_step
    if type(index) is not int or not 0 <= index <= total:
        raise ValueError("frame offset outside walk")
    k = min(steps - 1, index // frames_per_step)
    u = (index - k * frames_per_step) / frames_per_step
    ease = u*u*(3-2*u)
    root = ((k+u)*stride, 0, HIP_HEIGHT + .035*math.sin(math.pi*u)**2)
    swing = LEGS[k % 2]
    stance = LEGS[1-k%2]
    lanes = {"left": -LANE, "right": LANE}
    targets = {
        stance: ((k+.5)*stride, lanes[stance], ANKLE_HEIGHT),
        swing: ((k-.5+2*ease)*stride, lanes[swing],
                ANKLE_HEIGHT + lift*math.sin(math.pi*u)**2)
    }
    return root, targets, stance, swing


def solve_leg(hip, ankle):
    """Return thigh global Y angle, relative knee Y, relative ankle Y.

    The knee bends toward positive X. Legs move only within their X/Z planes.
    """
    dx, dz = ankle[0]-hip[0], ankle[2]-hip[2]
    if abs(ankle[1]-hip[1]) > 1e-8:
        raise ValueError("planar knee solution requires equal lateral coordinates")
    distance = math.hypot(dx, dz)
    if not .001 < distance < THIGH+SHIN-.001 or dz >= -.001:
        raise ValueError("unreachable leg target")
    ex, ez = dx/distance, dz/distance
    along = (THIGH*THIGH-SHIN*SHIN+distance*distance)/(2*distance)
    out = math.sqrt(max(0, THIGH*THIGH-along*along))
    kx, kz = ex*along-ez*out, ez*along+ex*out
    thigh = math.atan2(-kx, -kz)
    shin = math.atan2(-(dx-kx), -(dz-kz))
    return thigh, shin-thigh, -shin


def material(name, color):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color,1)
    m.use_nodes = True
    p = m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value = (*color,1)
    p.inputs["Roughness"].default_value = .65
    return m


def parented_object(scene, name, data=None, parent=None, loc=(0,0,0)):
    ob = bpy.data.objects.new(name,data)
    scene.collection.objects.link(ob)
    ob.parent = parent
    ob.location = loc
    return ob


def solid(scene,name,loc,scale,mat,parent=None,shape="sphere"):
    geometry = bpy.data.meshes.new(name)
    model = bmesh.new()
    if shape=="sphere":
        bmesh.ops.create_uvsphere(model,u_segments=18,v_segments=12,radius=1)
    else:
        bmesh.ops.create_cube(model,size=2)
    for v in model.verts:
        for c in range(3):
            v.co[c] *= scale[c]
    model.to_mesh(geometry)
    model.free()
    if shape=="sphere":
        for polygon in geometry.polygons:
            polygon.use_smooth = True
    geometry.materials.append(mat)
    return parented_object(scene,name,geometry,parent,loc)


def build_walk(*, steps, step_length, lift, frames_per_step, authorized=False):
    if not authorized:
        raise ValueError("explicit blank synthetic scene authorization required")
    if not bpy.app.background or "--factory-startup" not in sys.argv or bpy.data.filepath:
        raise ValueError("requires fresh background factory-startup session; no loaded project")
    if bpy.data.scenes.get(SCENE_NAME) is not None:
        raise ValueError("synthetic scene name already exists")
    validate(steps,step_length,lift,frames_per_step)
    # Precompute and validate every pose before creating any scene or model.
    total=steps*frames_per_step
    pose_rows=[]
    for i in range(total+1):
        root,targets,stance,swing=contact_pose(i,steps,step_length,lift,frames_per_step)
        angles={}
        for leg,lane in (("left",-LANE),("right",LANE)):
            hip=(root[0],lane,root[2])
            angles[leg]=solve_leg(hip,targets[leg])
        pose_rows.append((root,targets,angles))

    scene=bpy.data.scenes.new(SCENE_NAME)
    scene.world=None
    scene.frame_start=1
    scene.frame_end=total+1
    scene.render.fps=FPS
    scene.render.threads_mode='FIXED'
    scene.render.threads=2
    scene.render.engine='CYCLES'
    scene.cycles.device='CPU'
    scene.cycles.samples=8
    scene.cycles.seed=0
    scene.cycles.use_denoising=False
    scene.render.resolution_x=96
    scene.render.resolution_y=96
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    teal=material("Original teal mannequin",(.08,.36,.32))
    warm=material("Original ochre mannequin",(.65,.30,.08))
    jointmat=material("Visible joint charcoal",(.11,.12,.14))
    cream=material("Neutral head and foot",(.58,.51,.42))
    groundmat=material("Synthetic study ground",(.17,.19,.19))
    root=parented_object(scene,"Walk root")
    solid(scene,"Pelvis",(0,0,.02),(.21,.33,.22),teal,root)
    solid(scene,"Torso",(0,0,.38),(.22,.33,.40),teal,root)
    solid(scene,"Unbranded geometric head",(0,0,.96),(.24,.28,.27),cream,root)
    for side in (-1,1):
        solid(scene,"Primitive arm",(0,side*.41,.32),(.095,.095,.29),warm,root)
    leg_objs={}
    for leg,lane in (("left",-LANE),("right",LANE)):
        hip=parented_object(scene,f"{leg} hip joint",parent=root,loc=(0,lane,0))
        knee=parented_object(scene,f"{leg} knee joint",parent=hip,loc=(0,0,-THIGH))
        ankle=parented_object(scene,f"{leg} ankle joint",parent=knee,loc=(0,0,-SHIN))
        hip.rotation_mode=knee.rotation_mode=ankle.rotation_mode='XYZ'
        mat=teal if leg=="left" else warm
        solid(scene,f"{leg} visible hip",(0,0,0),(.13,.13,.13),jointmat,hip)
        solid(scene,f"{leg} thigh beam",(0,0,-THIGH/2),(.105,.13,THIGH/2-.035),mat,hip)
        solid(scene,f"{leg} visible knee",(0,0,0),(.12,.12,.12),jointmat,knee)
        solid(scene,f"{leg} shin beam",(0,0,-SHIN/2),(.10,.11,SHIN/2-.025),mat,knee)
        solid(scene,f"{leg} horizontal foot",(.10,0,-ANKLE_HEIGHT/2),
              (.23,.13,ANKLE_HEIGHT/2),cream,ankle,"cube")
        contact=parented_object(scene,f"{leg} sole contact",parent=ankle,
                                 loc=(0,0,-ANKLE_HEIGHT))
        target=parented_object(scene,f"{leg} independent ankle target")
        target.empty_display_type='SPHERE'
        target.empty_display_size=.055
        leg_objs[leg]={"hip":hip,"knee":knee,"ankle":ankle,"contact":contact,"target":target}
    ground_center=steps*step_length/2
    solid(scene,"Synthetic flat contact ground",(ground_center,0,-.055),
          (max(5,ground_center+2),3,.055),groundmat,None,"cube")
    # The root, each joint, and world-space foot-target marker are independently keyed.
    for i,(r,targets,angles) in enumerate(pose_rows):
        f=i+1
        root.location=r
        root.keyframe_insert(data_path="location",frame=f,group="Root motion")
        for leg, objects in leg_objs.items():
            for part,value in zip(("hip","knee","ankle"),angles[leg]):
                obj=objects[part]
                obj.rotation_euler=(0,value,0)
                obj.keyframe_insert(data_path="rotation_euler",frame=f,group=f"{leg} joint motion")
            target=objects["target"]
            target.location=targets[leg]
            target.keyframe_insert(data_path="location",frame=f,group=f"{leg} contact target")
    for obj in [root]+[o for leg in leg_objs.values() for k,o in leg.items() if k!="contact"]:
        if obj.animation_data and obj.animation_data.action:
            for fc in obj.animation_data.action.fcurves:
                for p in fc.keyframe_points:
                    p.interpolation='LINEAR'
                fc.update()
    scene.frame_set(1)
    return scene,root,leg_objs


def make_demo(scene,steps,step_length):
    if scene.name!=SCENE_NAME or bpy.data.filepath:
        raise ValueError("demo available only in new synthetic scene")
    bpy.context.window.scene=scene
    center=Vector((steps*step_length/2,0,1.05))
    for label,offset,power,size in (("key",(-3,-4,5),650,3),
                                  ("fill",(4,-2,3),180,4),
                                  ("rim",(1,4,4),400,2)):
        data=bpy.data.lights.new(f"Demo {label}",'AREA')
        data.energy=power
        data.size=size
        ob=parented_object(scene,f"Demo {label}",data,loc=center+Vector(offset))
        ob.rotation_euler=(center-ob.location).to_track_quat('-Z','Y').to_euler()
    data=bpy.data.cameras.new("Synthetic walk camera")
    data.type='ORTHO'
    data.ortho_scale=max(4.2,steps*step_length+2.8)
    camera=parented_object(scene,"Synthetic walk camera",data,loc=center+Vector((2.6,-7,2.5)))
    camera.rotation_euler=(center-camera.location).to_track_quat('-Z','Y').to_euler()
    scene.camera=camera


def render_demo(scene,directory,frames_per_step):
    if scene.name!=SCENE_NAME or scene.camera is None:
        raise ValueError("needs synthetic scene and demo camera")
    bpy.context.window.scene=scene
    # Three distinct frames include a swing apex and next grounded pose.
    frames=(1,1+frames_per_step//2,1+frames_per_step)
    try:
        for label,frame in zip(("contact_start","swing_midpoint","contact_next"),frames):
            scene.frame_set(frame)
            scene.render.filepath=str(directory/f"{label}.png")
            bpy.ops.render.render(write_still=True,scene=scene.name)
    finally:
        scene.frame_set(1)


def parser():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--create-blank-test-scene",required=True,action="store_true")
    p.add_argument("--steps",required=True,type=int)
    p.add_argument("--step-length",required=True,type=float)
    p.add_argument("--lift",required=True,type=float)
    p.add_argument("--frames-per-step",required=True,type=int)
    p.add_argument("--save-blend",action="store_true")
    p.add_argument("--render-demo",action="store_true")
    p.add_argument("--output-dir",type=Path)
    return p


def main(argv=None):
    args=parser().parse_args(argv)
    if (args.save_blend or args.render_demo)!=(args.output_dir is not None):
        raise ValueError("output directory required exactly when saving or rendering")
    if args.output_dir is not None:
        output=args.output_dir.absolute()
        if output.exists() or output.is_symlink():
            raise ValueError("output directory must not exist")
    scene,root,legs=build_walk(steps=args.steps,step_length=args.step_length,lift=args.lift,
        frames_per_step=args.frames_per_step,authorized=args.create_blank_test_scene)
    if args.output_dir is not None:
        output.mkdir(mode=0o700,parents=False,exist_ok=False)
        if args.render_demo:
            make_demo(scene,args.steps,args.step_length)
            render_demo(scene,output,args.frames_per_step)
        if args.save_blend:
            bpy.context.window.scene=scene
            scene.frame_set(1)
            bpy.ops.wm.save_as_mainfile(filepath=str(output/"articulated_walk.blend"))
    print(json.dumps({"scene":scene.name,"frames":[scene.frame_start,scene.frame_end],
        "steps":args.steps,"step_length":args.step_length,"swing_lift":args.lift,
        "scope":"Synthetic planar kinematic walk; integer frame contact only."}))


if __name__=="__main__":
    try:
        main(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    except (ValueError,OSError) as exc:
        print(f"Walk error: {exc}",file=sys.stderr)
        sys.exit(2)
