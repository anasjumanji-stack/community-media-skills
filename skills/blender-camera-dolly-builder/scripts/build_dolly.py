#!/usr/bin/env python3
"""Build a smooth deterministic look-at camera dolly in an authorized fresh scene."""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

SCENE_NAME = "Camera_Dolly_Test"
MIN_TARGET_DISTANCE = .01


def vector3(value, label):
    if len(value) != 3 or not all(math.isfinite(x) and -1000 <= x <= 1000 for x in value):
        raise ValueError(f"{label} must be 3 finite coordinates in [-1000, 1000]")
    return Vector(value)


def build_dolly(*, start_position, end_position, target, lens_mm, start_frame,
                end_frame, authorized=False):
    if not authorized:
        raise ValueError("explicit blank synthetic scene authorization required")
    if not bpy.app.background or "--factory-startup" not in sys.argv or bpy.data.filepath:
        raise ValueError("requires fresh background factory-startup session; no loaded project")
    if bpy.data.scenes.get(SCENE_NAME) is not None:
        raise ValueError("synthetic scene name already exists")

    start = vector3(start_position, "start position")
    end = vector3(end_position, "end position")
    focus = vector3(target, "target")
    if not math.isfinite(lens_mm) or not 10 <= lens_mm <= 200:
        raise ValueError("lens-mm must be finite in [10, 200]")
    if type(start_frame) is not int or type(end_frame) is not int or not (
            1 <= start_frame < end_frame <= 10000 and end_frame - start_frame >= 4):
        raise ValueError("frames must be integers in [1, 10000], with at least four intervals")
    delta = end - start
    if delta.length < .001:
        raise ValueError("camera endpoints must differ")
    u = min(1.0, max(0.0, (focus - start).dot(delta) / delta.length_squared))
    if (focus - (start + delta * u)).length < MIN_TARGET_DISTANCE:
        raise ValueError("camera path must not pass within 0.01 world units of target")

    scene = bpy.data.scenes.new(SCENE_NAME)
    scene.world = None
    scene.frame_start = start_frame
    scene.frame_end = end_frame
    scene.render.threads_mode = 'FIXED'
    scene.render.threads = 2
    scene.render.fps = 24
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 8
    scene.cycles.seed = 0
    scene.cycles.use_denoising = False
    scene.render.resolution_x = 96
    scene.render.resolution_y = 96
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'

    target_obj = bpy.data.objects.new("Fixed look-at target", None)
    target_obj.empty_display_type = 'SPHERE'
    target_obj.empty_display_size = .15
    target_obj.location = focus
    scene.collection.objects.link(target_obj)

    camera_data = bpy.data.cameras.new("Dolly perspective camera")
    camera_data.type = 'PERSP'
    camera_data.lens = lens_mm
    camera_data.clip_start = .001
    camera_data.clip_end = 5000
    camera = bpy.data.objects.new("Animated dolly camera", camera_data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    track = camera.constraints.new('TRACK_TO')
    track.name = "Continuous fixed-target look-at"
    track.target = target_obj
    track.track_axis = 'TRACK_NEGATIVE_Z'
    track.up_axis = 'UP_Y'
    camera.location = start
    camera.keyframe_insert(data_path="location", frame=start_frame, group="Dolly position")
    camera.location = end
    camera.keyframe_insert(data_path="location", frame=end_frame, group="Dolly position")
    # Two cubic Bézier keys per axis. Time handles at one-third intervals make
    # x(t) linear in Bézier parameter; equal endpoint y handles give smoothstep.
    interval = (end_frame - start_frame) / 3.0
    action = camera.animation_data.action
    for fc in action.fcurves:
        if fc.data_path != "location":
            continue
        first, last = fc.keyframe_points
        for point in (first, last):
            point.interpolation = 'BEZIER'
            point.handle_left_type = 'FREE'
            point.handle_right_type = 'FREE'
        first.handle_left = (start_frame - interval, first.co.y)
        first.handle_right = (start_frame + interval, first.co.y)
        last.handle_left = (end_frame - interval, last.co.y)
        last.handle_right = (end_frame + interval, last.co.y)
        fc.extrapolation = 'CONSTANT'
        fc.update()
    scene.frame_set(start_frame)
    return scene, camera, target_obj


def make_demo(scene, focus):
    if scene.name != SCENE_NAME or bpy.data.filepath:
        raise ValueError("demo available only in the new synthetic scene")
    bpy.context.window.scene = scene
    focus = Vector(focus)
    def mat(name, color):
        material = bpy.data.materials.new(name)
        material.use_nodes = True
        node = material.node_tree.nodes.get("Principled BSDF")
        node.inputs["Base Color"].default_value = (*color, 1)
        node.inputs["Roughness"].default_value = .6
        return material
    def assign(name, material):
        obj = bpy.context.object
        obj.name = name
        obj.data.materials.append(material)
        return obj
    bpy.ops.mesh.primitive_cube_add(size=.8, location=focus + Vector((-.55, 0, -.21)))
    cube = assign("Synthetic ochre block", mat("Matte ochre", (.55,.26,.07)))
    bevel = cube.modifiers.new("Soft edge", 'BEVEL')
    bevel.width = .04
    bevel.segments = 3
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, radius=.50,
        location=focus + Vector((.42,.30,-.12)))
    sphere = assign("Synthetic teal sphere", mat("Matte teal", (.06,.36,.32)))
    for poly in sphere.data.polygons:
        poly.use_smooth = True
    bpy.ops.mesh.primitive_plane_add(size=20, location=focus + Vector((0,0,-.66)))
    assign("Synthetic ground", mat("Matte floor", (.16,.16,.16)))
    for label, offset, watts, size in (("Key", (-3,-4,5), 700, 3),
                                        ("Fill", (4,-2,3), 170, 4),
                                        ("Rim", (1,4,4), 350, 2)):
        data = bpy.data.lights.new(f"Demo {label}", 'AREA')
        data.energy = watts
        data.size = size
        obj = bpy.data.objects.new(f"Demo {label}", data)
        scene.collection.objects.link(obj)
        obj.location = focus + Vector(offset)
        obj.rotation_euler = (focus - obj.location).to_track_quat('-Z','Y').to_euler()
    return scene


def render_demo(scene, directory):
    if scene.camera is None or scene.name != SCENE_NAME:
        raise ValueError("demo needs authorized synthetic scene and camera")
    bpy.context.window.scene = scene
    frames = (scene.frame_start, (scene.frame_start + scene.frame_end)//2, scene.frame_end)
    try:
        for label, frame in zip(("start", "midpoint", "end"), frames):
            scene.frame_set(frame)
            scene.render.filepath = str(directory / f"{label}.png")
            bpy.ops.render.render(write_still=True, scene=scene.name)
    finally:
        scene.frame_set(scene.frame_start)


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--create-blank-test-scene", required=True, action="store_true")
    p.add_argument("--start-position", type=float, nargs=3, required=True)
    p.add_argument("--end-position", type=float, nargs=3, required=True)
    p.add_argument("--target", type=float, nargs=3, required=True)
    p.add_argument("--lens-mm", type=float, required=True)
    p.add_argument("--start-frame", type=int, required=True)
    p.add_argument("--end-frame", type=int, required=True)
    p.add_argument("--render-demo", action="store_true")
    p.add_argument("--save-blend", action="store_true")
    p.add_argument("--output-dir", type=Path)
    return p


def main(argv=None):
    args = parser().parse_args(argv)
    if (args.save_blend or args.render_demo) != (args.output_dir is not None):
        raise ValueError("output directory required exactly when saving or rendering")
    if args.output_dir is not None:
        output = args.output_dir.absolute()
        if output.exists() or output.is_symlink():
            raise ValueError("output directory must not exist")
    scene, camera, target_obj = build_dolly(start_position=args.start_position,
        end_position=args.end_position, target=args.target, lens_mm=args.lens_mm,
        start_frame=args.start_frame, end_frame=args.end_frame,
        authorized=args.create_blank_test_scene)
    if args.output_dir is not None:
        output.mkdir(mode=0o700, parents=False, exist_ok=False)
        if args.render_demo:
            make_demo(scene, args.target)
            render_demo(scene, output)
        if args.save_blend:
            bpy.context.window.scene = scene
            scene.frame_set(scene.frame_start)
            bpy.ops.wm.save_as_mainfile(filepath=str(output / "camera_dolly.blend"))
    print(json.dumps({"scene": scene.name, "start": args.start_position,
        "end": args.end_position, "target": list(target_obj.location),
        "lens_mm": camera.data.lens, "frames": [scene.frame_start, scene.frame_end],
        "easing": "cubic smoothstep", "scope": "Synthetic camera motion prototype only."}))


if __name__ == "__main__":
    try:
        main(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    except (ValueError, OSError) as exc:
        print(f"Dolly error: {exc}", file=sys.stderr)
        sys.exit(2)
