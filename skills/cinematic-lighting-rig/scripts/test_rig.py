"""Run in fresh background factory-startup Blender with --python-exit-code 2."""
import copy
import math
import sys
sys.dont_write_bytecode = True
import tempfile
import unittest
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import create_rig as rig

TARGET = (0, 0, 1)
SPECS = {
    "key": {"position": (-3, -4, 5), "power": 650, "size": 3},
    "fill": {"position": (4, -2, 3), "power": 180, "size": 4},
    "rim": {"position": (1, 4, 4), "power": 400, "size": 2},
}
CLI = ["--create-blank-test-scene", "--target", "0", "0", "1",
       "--key-position", "-3", "-4", "5", "--key-power", "650", "--key-size", "3",
       "--fill-position", "4", "-2", "3", "--fill-power", "180", "--fill-size", "4",
       "--rim-position", "1", "4", "4", "--rim-power", "400", "--rim-size", "2"]


class RigTests(unittest.TestCase):
    def tearDown(self):
        scene = bpy.data.scenes.get(rig.SCENE_NAME)
        if scene:
            if bpy.context.window.scene == scene:
                bpy.context.window.scene = next(s for s in bpy.data.scenes if s != scene)
            # Remove only test-created data in this authorized synthetic test process.
            bpy.data.scenes.remove(scene)

    def create(self, **kwargs):
        return rig.create_rig(target=TARGET, light_specs=SPECS, authorized=True, **kwargs)

    def test_actual_lights_and_aim(self):
        scene, lights = self.create()
        self.assertEqual(set(lights), set(SPECS))
        self.assertEqual(len(scene.objects), 3)
        self.assertEqual(scene.render.engine, "CYCLES")
        self.assertEqual(scene.cycles.device, "CPU")
        self.assertEqual(scene.render.threads, 2)
        for name, light in lights.items():
            self.assertEqual(tuple(light.location), SPECS[name]["position"])
            self.assertEqual(light.data.type, "AREA")
            self.assertEqual(light.data.shape, "DISK")
            self.assertAlmostEqual(light.data.energy, SPECS[name]["power"])
            self.assertAlmostEqual(light.data.size, SPECS[name]["size"])
            axis = light.rotation_euler.to_quaternion() @ Vector((0, 0, -1))
            direction = (Vector(TARGET) - light.location).normalized()
            self.assertGreater(axis.dot(direction), .999999)

    def test_default_no_world(self):
        scene, _ = self.create()
        self.assertIsNone(scene.world)

    def test_explicit_world(self):
        scene, _ = self.create(world_rgb=(.1, .2, .3), world_strength=.5)
        node = scene.world.node_tree.nodes.get("Background")
        for expected, actual in zip((.1, .2, .3, 1), node.inputs["Color"].default_value):
            self.assertAlmostEqual(expected, actual, places=6)
        self.assertAlmostEqual(node.inputs["Strength"].default_value, .5)

    def test_startup_scene_unmodified(self):
        startup = bpy.context.scene
        snapshot = [(o.name, tuple(o.location), tuple(o.rotation_euler), o.type)
                    for o in startup.objects]
        old_world = startup.world
        old_engine = startup.render.engine
        scene, _ = self.create()
        self.assertNotEqual(scene, startup)
        self.assertEqual(snapshot, [(o.name, tuple(o.location), tuple(o.rotation_euler), o.type)
                                    for o in startup.objects])
        self.assertEqual(old_world, startup.world)
        self.assertEqual(old_engine, startup.render.engine)
        self.assertEqual(startup, bpy.context.scene)

    def test_unauthorized_never_creates_scene(self):
        with self.assertRaises(ValueError):
            rig.create_rig(target=TARGET, light_specs=SPECS, authorized=False)
        self.assertIsNone(bpy.data.scenes.get(rig.SCENE_NAME))

    def test_missing_world_parameter_rejected_before_creation(self):
        for kw in ({"world_rgb": (.2,.2,.2)}, {"world_strength": .5},
                   {"world_rgb": (2,.2,.2), "world_strength": .5}):
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                self.create(**kw)
            self.assertIsNone(bpy.data.scenes.get(rig.SCENE_NAME))

    def test_invalid_specs_and_target_rejected_before_creation(self):
        for field, value in (("power", -1), ("size", 0), ("position", TARGET),
                             ("position", (float("nan"), 0, 0))):
            bad = copy.deepcopy(SPECS)
            bad["key"][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                rig.create_rig(target=TARGET, light_specs=bad, authorized=True)
            self.assertIsNone(bpy.data.scenes.get(rig.SCENE_NAME))

    def test_scene_collision_refused(self):
        self.create()
        with self.assertRaisesRegex(ValueError, "name already exists"):
            self.create()

    def test_default_cli_creates_only_new_scene(self):
        rig.main(CLI)
        scene = bpy.data.scenes[rig.SCENE_NAME]
        self.assertEqual(len(scene.objects), 3)
        self.assertIsNone(scene.camera)
        self.assertEqual(bpy.data.filepath, "")

    def test_cli_output_collision_refused_before_creation(self):
        with tempfile.TemporaryDirectory() as directory:
            existing = Path(directory)
            sentinel = existing / "untouched.txt"
            sentinel.write_text("synthetic sentinel", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "must not exist"):
                rig.main(CLI + ["--save-blend", "--output-dir", directory])
            self.assertEqual(sentinel.read_text(encoding="utf-8"), "synthetic sentinel")
            self.assertIsNone(bpy.data.scenes.get(rig.SCENE_NAME))

    def test_tiny_real_pixel_comparison(self):
        scene, lights = self.create()
        rig.make_demo(scene, TARGET)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            rig.compare_demo(scene, lights, root)
            images = []
            data = []
            try:
                for name in ("key_only.png", "full_rig.png"):
                    path = root / name
                    self.assertTrue(path.is_file())
                    image = bpy.data.images.load(str(path), check_existing=False)
                    images.append(image)
                    self.assertEqual(tuple(image.size), (96, 96))
                    values = list(image.pixels)
                    self.assertEqual(len(values), 96*96*4)
                    self.assertTrue(all(math.isfinite(v) for v in values))
                    data.append(values)
                diff = sum(abs(a-b) for i,(a,b) in enumerate(zip(*data)) if i%4!=3)/(96*96*3)
                self.assertGreater(diff, .001)
                self.assertLess(sum(p.stat().st_size for p in root.iterdir()), 20*1024*1024)
                self.assertTrue(all(not o.hide_render for o in lights.values()))
                print(f"Actual 96x96 key-only/full-rig RGB difference: {diff:.6f}")
            finally:
                for image in images:
                    bpy.data.images.remove(image)

    def test_outdir_without_save_or_render_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory) / "new"
            with self.assertRaises(ValueError):
                rig.main(CLI + ["--output-dir", str(out)])
            self.assertFalse(out.exists())


if __name__ == "__main__":
    result = unittest.TextTestRunner(verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(RigTests))
    if not result.wasSuccessful():
        raise RuntimeError("rig structural tests failed")
