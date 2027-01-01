"""Run with Blender background factory-startup, two threads, --python-exit-code 2."""
import math
import sys
sys.dont_write_bytecode = True
import tempfile
import unittest
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_dolly as dolly

START = (-3, -6, 2.5)
END = (2, -4, 1.8)
TARGET = (0, 0, 1)
OPTIONS = dict(start_position=START, end_position=END, target=TARGET,
               lens_mm=45, start_frame=1, end_frame=49, authorized=True)
CLI = ["--create-blank-test-scene", "--start-position", "-3", "-6", "2.5",
       "--end-position", "2", "-4", "1.8", "--target", "0", "0", "1",
       "--lens-mm", "45", "--start-frame", "1", "--end-frame", "49"]


class DollyTests(unittest.TestCase):
    def tearDown(self):
        scene = bpy.data.scenes.get(dolly.SCENE_NAME)
        if scene:
            if bpy.context.window.scene == scene:
                bpy.context.window.scene = next(s for s in bpy.data.scenes if s != scene)
            # Only test-created scene in this authorized disposable process.
            bpy.data.scenes.remove(scene)

    def create(self, **kwargs):
        return dolly.build_dolly(**{**OPTIONS, **kwargs})

    def evaluate(self, scene, camera, frame):
        bpy.context.window.scene = scene
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        return camera.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world.copy()

    def test_actual_frame_positions_and_look_at(self):
        scene, camera, focus = self.create()
        for frame, fraction in ((1, 0), (25, .5), (49, 1)):
            m = self.evaluate(scene, camera, frame)
            expected = Vector(START).lerp(Vector(END), fraction)
            self.assertLess((m.translation - expected).length, 1e-5)
            axis = m.to_quaternion() @ Vector((0,0,-1))
            desired = (focus.location - m.translation).normalized()
            self.assertGreater(axis.dot(desired), .999999)
        self.assertEqual(camera.data.lens, 45)

    def test_smoothstep_quarter_and_three_quarter(self):
        scene, camera, _ = self.create()
        for frame, t in ((13, .25), (37, .75)):
            m = self.evaluate(scene, camera, frame)
            u = t*t*(3-2*t)
            expected = Vector(START).lerp(Vector(END), u)
            self.assertLess((m.translation-expected).length, 1e-5)
            self.assertGreater((m.translation-Vector(START).lerp(Vector(END), t)).length,.01)
        points = [p for fc in camera.animation_data.action.fcurves for p in fc.keyframe_points]
        self.assertEqual(len(points), 6)
        self.assertTrue(all(p.interpolation=='BEZIER' for p in points))

    def test_smooth_motion_starts_and_ends_slower_than_middle(self):
        scene, camera, _ = self.create()
        def dist(a,b):
            return (self.evaluate(scene,camera,a).translation -
                    self.evaluate(scene,camera,b).translation).length
        self.assertLess(dist(1,2),dist(24,25))
        self.assertLess(dist(48,49),dist(24,25))

    def test_no_world_and_render_limits(self):
        scene, camera, target = self.create()
        self.assertIsNone(scene.world)
        self.assertEqual(scene.render.threads,2)
        self.assertEqual(scene.cycles.device,"CPU")
        self.assertEqual(scene.cycles.samples,8)
        self.assertEqual(scene.render.resolution_x,96)
        self.assertEqual(scene.render.resolution_y,96)
        self.assertEqual(len(scene.objects),2)
        self.assertEqual(scene.camera,camera)

    def test_original_startup_scene_unmodified(self):
        original = bpy.context.scene
        snapshot = [(o.name, tuple(o.location), tuple(o.rotation_euler), o.type)
                    for o in original.objects]
        frame_range = original.frame_start, original.frame_end
        world, original_camera = original.world, original.camera
        self.create()
        self.assertEqual(snapshot, [(o.name, tuple(o.location), tuple(o.rotation_euler), o.type)
                                    for o in original.objects])
        self.assertEqual(frame_range,(original.frame_start,original.frame_end))
        self.assertEqual(world,original.world)
        self.assertEqual(original_camera,original.camera)
        self.assertEqual(original,bpy.context.scene)

    def test_requires_authorization_and_rejects_duplicate_scene(self):
        with self.assertRaises(ValueError):
            self.create(authorized=False)
        self.assertIsNone(bpy.data.scenes.get(dolly.SCENE_NAME))
        self.create()
        with self.assertRaisesRegex(ValueError,"name already exists"):
            self.create()

    def test_invalid_motion_and_parameters_no_scene(self):
        for change in (
            {"end_position":START},
            {"target":START},
            {"target":tuple((a+b)/2 for a,b in zip(START,END))},
            {"start_position":(float("nan"),0,0)},
            {"lens_mm":0}, {"lens_mm":float("inf")},
            {"start_frame":True}, {"end_frame":3}, {"end_frame":10001}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.create(**change)
            self.assertIsNone(bpy.data.scenes.get(dolly.SCENE_NAME))

    def test_existing_output_directory_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d) / "sentinel.txt"
            p.write_text("untouched",encoding="utf-8")
            with self.assertRaisesRegex(ValueError,"must not exist"):
                dolly.main(CLI+["--save-blend","--output-dir",d])
            self.assertEqual(p.read_text(encoding="utf-8"),"untouched")
            self.assertIsNone(bpy.data.scenes.get(dolly.SCENE_NAME))

    def test_output_dir_without_explicit_action_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"new"
            with self.assertRaises(ValueError):
                dolly.main(CLI+["--output-dir",str(p)])
            self.assertFalse(p.exists())

    def test_default_cli_builds_animation_no_file(self):
        dolly.main(CLI)
        scene=bpy.data.scenes[dolly.SCENE_NAME]
        self.assertEqual(len(scene.objects),2)
        self.assertEqual(bpy.data.filepath,"")

    def test_actual_tiny_render_comparison(self):
        scene,camera,focus=self.create()
        dolly.make_demo(scene,TARGET)
        with tempfile.TemporaryDirectory() as d:
            directory=Path(d)
            dolly.render_demo(scene,directory)
            values=[];images=[]
            try:
                for label in ("start","midpoint","end"):
                    path=directory/f"{label}.png"
                    self.assertTrue(path.is_file())
                    image=bpy.data.images.load(str(path),check_existing=False)
                    images.append(image)
                    self.assertEqual(tuple(image.size),(96,96))
                    pixels=list(image.pixels)
                    self.assertEqual(len(pixels),96*96*4)
                    self.assertTrue(all(math.isfinite(p) for p in pixels))
                    values.append(pixels)
                diffs=[]
                for a,b in zip(values,values[1:]):
                    diffs.append(sum(abs(x-y) for i,(x,y) in enumerate(zip(a,b)) if i%4!=3)/(96*96*3))
                self.assertTrue(all(d>.001 for d in diffs))
                self.assertLess(sum(p.stat().st_size for p in directory.iterdir()),20*1024*1024)
                self.assertEqual(scene.frame_current,scene.frame_start)
                print("Actual start→middle / middle→end RGB differences:",diffs)
            finally:
                for image in images:
                    bpy.data.images.remove(image)


if __name__=="__main__":
    result=unittest.TextTestRunner(verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(DollyTests))
    if not result.wasSuccessful():
        raise RuntimeError("dolly tests failed")
