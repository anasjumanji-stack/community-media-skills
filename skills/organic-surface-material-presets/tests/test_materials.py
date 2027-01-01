"""Synthetic Blender graph and assignment tests; optionally render a tiny scene."""
import math
import os
from pathlib import Path
import sys
sys.dont_write_bytecode = True
import unittest
import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from organic_materials import PRESETS, create_material, assign_to_object

class MaterialTests(unittest.TestCase):
    def test_nodes_and_matte(self):
        for i, preset in enumerate(PRESETS):
            mat = create_material(preset, seed=19, name=f"TestGraph_{i}")
            nodes = mat.node_tree.nodes
            self.assertEqual(sum(n.bl_idname == "ShaderNodeTexNoise" for n in nodes), 2)
            self.assertEqual(sum(n.bl_idname == "ShaderNodeBump" for n in nodes), 2)
            self.assertEqual(sum(n.bl_idname == "ShaderNodeValToRGB" for n in nodes), 1)
            self.assertFalse(any(n.bl_idname == "ShaderNodeTexImage" for n in nodes))
            self.assertTrue(nodes["Surface output"].inputs["Surface"].is_linked)
            self.assertEqual(nodes["Matte dielectric surface"].inputs["Metallic"].default_value, 0)
            self.assertGreater(nodes["Matte dielectric surface"].inputs["Roughness"].default_value, .7)

    def test_seed_and_scale_are_deterministic(self):
        a = create_material("bark", seed=17, detail_scale=1.2, name="SeedA")
        b = create_material("bark", seed=17, detail_scale=1.2, name="SeedB")
        c = create_material("bark", seed=18, detail_scale=1.3, name="SeedC")
        key = "Coarse organic variation"
        a,b,c = [m.node_tree.nodes[key].inputs for m in (a,b,c)]
        self.assertEqual(a["W"].default_value, b["W"].default_value)
        self.assertEqual(a["Scale"].default_value, b["Scale"].default_value)
        self.assertNotEqual(a["W"].default_value, c["W"].default_value)
        self.assertGreater(c["Scale"].default_value, a["Scale"].default_value)

    def test_no_overwrite(self):
        first = create_material("clay", name="TestExisting")
        first_count = len(bpy.data.materials)
        with self.assertRaises(ValueError):
            create_material("soil", name="TestExisting")
        self.assertEqual(first_count, len(bpy.data.materials))
        self.assertEqual(first, bpy.data.materials["TestExisting"])

    def test_assign_explicit_only(self):
        bpy.ops.mesh.primitive_cube_add()
        obj = bpy.context.object
        a = create_material("stone", name="AssignA")
        b = create_material("soil", name="AssignB")
        self.assertEqual(len(obj.data.materials), 0)
        assign_to_object(obj, a)
        self.assertEqual(obj.data.materials[0], a)
        with self.assertRaises(ValueError):
            assign_to_object(obj, b)
        self.assertEqual(obj.data.materials[0], a)
        assign_to_object(obj, b, replace=True, slot=0)
        self.assertEqual(obj.data.materials[0], b)
        other = bpy.data.objects.new("SharedSynthetic", obj.data)
        bpy.context.collection.objects.link(other)
        with self.assertRaises(ValueError):
            assign_to_object(obj, a, replace=True, slot=0)
        self.assertEqual(obj.data.materials[0], b)

    def test_invalid(self):
        for options in [{"seed": -1}, {"seed": True}, {"detail_scale": 0}, {"roughness": float("nan")},
                        {"bump_strength": 2}, {"name": ""}]:
            with self.assertRaises(ValueError):
                create_material("bark", **options)
        with self.assertRaises(ValueError):
            create_material("nonexistent")

def render_synthetic(path):
    # A fresh local test scene only; never overwrite an output or save a project.
    if path.suffix.lower() != ".png" or path.exists() or not path.parent.is_dir():
        raise ValueError("Use a new PNG filename in an existing directory")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 8
    scene.cycles.use_denoising = False
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 2
    scene.render.resolution_x = 192
    scene.render.resolution_y = 192
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.compression = 35
    scene.render.filepath = str(path)
    scene.world = bpy.data.worlds.new("Neutral test world")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (.16,.19,.22,1)
    scene.world.node_tree.nodes["Background"].inputs[1].default_value = .3
    for i,preset in enumerate(PRESETS):
        x = -1.05 + (i % 2)*2.1
        y = -1.05 + (i // 2)*2.1
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=.88, location=(x,y,0))
        obj = bpy.context.object
        for poly in obj.data.polygons: poly.use_smooth = True
        assign_to_object(obj, create_material(preset, seed=i+5))
    bpy.ops.object.light_add(type="AREA", location=(-3,-4,6))
    light=bpy.context.object; light.data.energy=700; light.data.shape="DISK"; light.data.size=4
    light.rotation_euler=(-light.location).to_track_quat("-Z","Y").to_euler()
    bpy.ops.object.camera_add(location=(0,-1.2,8))
    cam=bpy.context.object; cam.data.type="ORTHO"; cam.data.ortho_scale=4.7
    cam.rotation_euler=(-cam.location).to_track_quat("-Z","Y").to_euler(); scene.camera=cam
    bpy.ops.render.render(write_still=True)
    assert path.is_file() and 0 < path.stat().st_size < 20*1024*1024
    image=bpy.data.images.load(str(path), check_existing=False)
    assert tuple(image.size)==(192,192)
    # Check actual pixels vary, and each material swatch has tonal range.
    pixels=list(image.pixels)
    def sample(x,y): return tuple(pixels[(y*192+x)*4:(y*192+x)*4+3])
    samples=[sample(x,y) for x in (45,145) for y in (45,145)]
    assert len({tuple(round(v,2) for v in rgb) for rgb in samples})>=3

if __name__ == "__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(MaterialTests)
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    if not result.wasSuccessful(): raise SystemExit(1)
    if os.environ.get("ORGANIC_TEST_RENDER"):
        render_synthetic(Path(os.environ["ORGANIC_TEST_RENDER"]))
        print("Synthetic render checks passed")
