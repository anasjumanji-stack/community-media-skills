#!/usr/bin/env python3
"""Create explicit three-point area lights in a fresh synthetic Blender scene."""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

SCENE_NAME = "Cinematic_Rig_Test"
LIGHTS = ("key", "fill", "rim")


def finite_vec(values, low, high, label):
    if len(values) != 3 or not all(math.isfinite(v) and low <= v <= high for v in values):
        raise ValueError(f"{label} must contain 3 finite values in [{low}, {high}]")
    return tuple(float(v) for v in values)


def bounded_number(value, low, high, label):
    if not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f"{label} must be finite in [{low}, {high}]")
    return float(value)


def create_rig(*, target, light_specs, world_rgb=None, world_strength=None,
               authorized=False):
    """Return a newly created scene and a dict of lights; leave existing startup scenes intact."""
    if not authorized:
        raise ValueError("explicit blank synthetic scene authorization required")
    if not bpy.app.background or "--factory-startup" not in sys.argv or bpy.data.filepath:
        raise ValueError("requires a fresh background factory-startup session; no loaded project")
    if bpy.data.scenes.get(SCENE_NAME) is not None:
        raise ValueError("synthetic scene name already exists")
    target = finite_vec(target, -1000, 1000, "target")
    if set(light_specs) != set(LIGHTS):
        raise ValueError("provide exactly key, fill and rim light specifications")
    validated = {}
    for name in LIGHTS:
        spec = light_specs[name]
        if set(spec) != {"position", "power", "size"}:
            raise ValueError(f"{name}: specify position, power and size")
        pos = finite_vec(spec["position"], -1000, 1000, f"{name} position")
        if (Vector(target) - Vector(pos)).length < 0.001:
            raise ValueError(f"{name} position must differ from target")
        power = bounded_number(spec["power"], 0.01, 100000, f"{name} power")
        size = bounded_number(spec["size"], 0.01, 100, f"{name} size")
        validated[name] = (pos, power, size)
    if (world_rgb is None) != (world_strength is None):
        raise ValueError("world color and strength must both be explicitly supplied")
    if world_rgb is not None:
        world_rgb = finite_vec(world_rgb, 0, 1, "linear world RGB")
        world_strength = bounded_number(world_strength, 0, 10, "world strength")

    scene = bpy.data.scenes.new(SCENE_NAME)
    scene.world = None
    scene.render.threads_mode = 'FIXED'
    scene.render.threads = 2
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
    if world_rgb is not None:
        world = bpy.data.worlds.new("Explicit_Rig_World")
        world.use_nodes = True
        bg = world.node_tree.nodes.get("Background")
        bg.inputs["Color"].default_value = (*world_rgb, 1.0)
        bg.inputs["Strength"].default_value = world_strength
        scene.world = world
    lights = {}
    for name in LIGHTS:
        pos, power, size = validated[name]
        data = bpy.data.lights.new(f"Rig_{name}_area", type='AREA')
        data.energy = power
        data.shape = 'DISK'
        data.size = size
        obj = bpy.data.objects.new(f"Rig_{name}", data)
        scene.collection.objects.link(obj)
        obj.location = pos
        obj.rotation_euler = (Vector(target) - obj.location).to_track_quat('-Z', 'Y').to_euler()
        lights[name] = obj
    return scene, lights


def make_demo(scene, target):
    """Add only original simple geometric subjects to the authorized synthetic scene."""
    if scene.name != SCENE_NAME or bpy.data.filepath:
        raise ValueError("demo available only in the new synthetic scene")
    bpy.context.window.scene = scene
    target = Vector(target)

    def material(name, color, roughness):
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        shader = mat.node_tree.nodes.get("Principled BSDF")
        shader.inputs["Base Color"].default_value = (*color, 1.0)
        shader.inputs["Roughness"].default_value = roughness
        return mat

    def materialize(name, mat):
        obj = bpy.context.object
        obj.name = name
        obj.data.materials.append(mat)
        return obj

    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16,
        radius=0.63, location=target + Vector((-.37, 0, -0.12)))
    sphere = materialize("Synthetic sphere",
                         material("Demo matte teal", (.08, .34, .28), .54))
    for poly in sphere.data.polygons:
        poly.use_smooth = True
    bpy.ops.mesh.primitive_cube_add(size=.7, location=target + Vector((.52, .12, -.37)))
    cube = materialize("Synthetic cube", material("Demo matte ochre", (.45, .21, .07), .62))
    bevel = cube.modifiers.new("Small bevel", 'BEVEL')
    bevel.width = .045
    bevel.segments = 3
    cube.modifiers.new("Weighted normals", 'WEIGHTED_NORMAL')
    bpy.ops.mesh.primitive_plane_add(size=12, location=target + Vector((0, 0, -.76)))
    materialize("Synthetic floor", material("Demo neutral floor", (.16, .16, .16), .8))
    camdata = bpy.data.cameras.new("Synthetic camera")
    cam = bpy.data.objects.new("Synthetic camera", camdata)
    scene.collection.objects.link(cam)
    cam.location = target + Vector((2.6, -5.6, 2.7))
    cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()
    camdata.type = 'ORTHO'
    camdata.ortho_scale = 3.25
    scene.camera = cam
    return scene


def compare_demo(scene, lights, directory):
    """Render key-only and full-rig variants; restore full-rig visibility afterwards."""
    if scene.camera is None:
        raise ValueError("demo scene must have its synthetic camera")
    bpy.context.window.scene = scene
    previous = {name: obj.hide_render for name, obj in lights.items()}
    try:
        lights["fill"].hide_render = True
        lights["rim"].hide_render = True
        scene.render.filepath = str(directory / "key_only.png")
        bpy.ops.render.render(write_still=True, scene=scene.name)
        for obj in lights.values():
            obj.hide_render = False
        scene.render.filepath = str(directory / "full_rig.png")
        bpy.ops.render.render(write_still=True, scene=scene.name)
    finally:
        for name, obj in lights.items():
            obj.hide_render = previous[name]


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--create-blank-test-scene", action="store_true", required=True)
    p.add_argument("--target", type=float, nargs=3, required=True)
    for name in LIGHTS:
        p.add_argument(f"--{name}-position", type=float, nargs=3, required=True)
        p.add_argument(f"--{name}-power", type=float, required=True)
        p.add_argument(f"--{name}-size", type=float, required=True)
    p.add_argument("--world-rgb", type=float, nargs=3)
    p.add_argument("--world-strength", type=float)
    p.add_argument("--save-blend", action="store_true")
    p.add_argument("--render-demo", action="store_true")
    p.add_argument("--output-dir", type=Path)
    return p


def main(argv=None):
    args = parser().parse_args(argv)
    if (args.save_blend or args.render_demo) != (args.output_dir is not None):
        raise ValueError("output directory required exactly when saving or rendering")
    if args.output_dir is not None:
        # Explicit unique directory is required; never reuse an existing path.
        output = args.output_dir.absolute()
        if output.exists() or output.is_symlink():
            raise ValueError("output directory must not exist")
    specs = {name: {field: getattr(args, f"{name}_{field}")
                    for field in ("position", "power", "size")}
             for name in LIGHTS}
    scene, lights = create_rig(target=args.target, light_specs=specs,
        world_rgb=args.world_rgb, world_strength=args.world_strength,
        authorized=args.create_blank_test_scene)
    if args.output_dir is not None:
        # mkdir is atomic for a new final component, including a dangling symlink.
        output.mkdir(mode=0o700, parents=False, exist_ok=False)
        if args.render_demo:
            make_demo(scene, args.target)
            compare_demo(scene, lights, output)
        if args.save_blend:
            bpy.context.window.scene = scene
            bpy.ops.wm.save_as_mainfile(filepath=str(output / "lighting_rig.blend"))
    print(json.dumps({"scene": scene.name, "lights": {
        name: {"position": list(obj.location), "power_watts": obj.data.energy,
               "size_world_units": obj.data.size}
        for name, obj in lights.items()}, "explicit_world": scene.world is not None,
        "scope": "Synthetic scene only; no aesthetic quality claim."}))


if __name__ == "__main__":
    try:
        main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    except (ValueError, OSError) as exc:
        print(f"Rig error: {exc}", file=sys.stderr)
        sys.exit(2)
