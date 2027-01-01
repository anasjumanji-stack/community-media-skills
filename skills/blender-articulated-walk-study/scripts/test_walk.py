"""Run in independent background factory-startup Blender with --python-exit-code 2."""
import math
import sys
sys.dont_write_bytecode = True
import tempfile
import unittest
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
import build_walk as walk

PARAMS=dict(steps=4,step_length=.45,lift=.16,frames_per_step=12,authorized=True)
CLI=["--create-blank-test-scene","--steps","4","--step-length",".45",
     "--lift",".16","--frames-per-step","12"]


class WalkTests(unittest.TestCase):
    def tearDown(self):
        scene=bpy.data.scenes.get(walk.SCENE_NAME)
        if scene:
            if bpy.context.window.scene==scene:
                bpy.context.window.scene=next(s for s in bpy.data.scenes if s!=scene)
            bpy.data.scenes.remove(scene)

    def create(self,**kwargs):
        return walk.build_walk(**{**PARAMS,**kwargs})

    def evaluated(self,scene,index,root,legs):
        bpy.context.window.scene=scene
        scene.frame_set(index+1)
        bpy.context.view_layer.update()
        dg=bpy.context.evaluated_depsgraph_get()
        matrix=lambda obj:obj.evaluated_get(dg).matrix_world.copy()
        return matrix(root),{leg:{part:matrix(obj) for part,obj in objects.items()}
                            for leg,objects in legs.items()}

    def test_actual_evaluated_root_and_ankles_every_integer_frame(self):
        scene,root,legs=self.create()
        max_error=0
        for i in range(49):
            expected,targets,stance,swing=walk.contact_pose(i,4,.45,.16,12)
            pelvis,matrices=self.evaluated(scene,i,root,legs)
            self.assertLess((pelvis.translation-Vector(expected)).length,1e-5)
            for leg in walk.LEGS:
                values=matrices[leg]
                error=(values["ankle"].translation-Vector(targets[leg])).length
                max_error=max(error,max_error)
                self.assertLess(error,1e-5)
                self.assertLess((values["target"].translation-Vector(targets[leg])).length,1e-5)
                normal=values["ankle"].to_quaternion() @ Vector((0,0,1))
                self.assertGreater(normal.dot(Vector((0,0,1))),.999999)
                self.assertGreaterEqual(values["contact"].translation.z,-1e-5)
        print("MAX actual integer-frame ankle target error",max_error)

    def test_stance_positions_constant_and_swing_apex_moved(self):
        scene,root,legs=self.create()
        for step in range(4):
            stance=walk.LEGS[1-step%2];swing=walk.LEGS[step%2]
            start=self.evaluated(scene,step*12,root,legs)[1]
            mid=self.evaluated(scene,step*12+6,root,legs)[1]
            end=self.evaluated(scene,(step+1)*12,root,legs)[1]
            a,b,c=(x[stance]["contact"].translation for x in (start,mid,end))
            self.assertLess((a-b).length,1e-5)
            self.assertLess((a-c).length,1e-5)
            self.assertAlmostEqual(a.z,0,places=5)
            sw0,swmid,swend=(x[swing]["contact"].translation for x in (start,mid,end))
            self.assertAlmostEqual(sw0.z,0,places=5)
            self.assertAlmostEqual(swmid.z,.16,places=5)
            self.assertAlmostEqual(swend.z,0,places=5)
            self.assertGreater(swmid.x,sw0.x+.35)
            self.assertAlmostEqual(swend.x-sw0.x,.9,places=5)

    def test_joint_hierarchy_independent_actions_and_lengths(self):
        scene,root,legs=self.create()
        actions=set()
        for leg,parts in legs.items():
            self.assertEqual(parts["hip"].parent,root)
            self.assertEqual(parts["knee"].parent,parts["hip"])
            self.assertEqual(parts["ankle"].parent,parts["knee"])
            self.assertIsNone(parts["target"].parent)
            for part in ("hip","knee","ankle","target"):
                action=parts[part].animation_data.action
                self.assertIsNotNone(action)
                actions.add(action.as_pointer())
                for fc in action.fcurves:
                    self.assertEqual(len(fc.keyframe_points),49)
                    self.assertTrue(all(p.interpolation=='LINEAR' for p in fc.keyframe_points))
        self.assertEqual(len(actions),8)
        self.assertIsNotNone(root.animation_data.action)
        matrices=self.evaluated(scene,7,root,legs)[1]
        for m in matrices.values():
            self.assertAlmostEqual((m["hip"].translation-m["knee"].translation).length,.72,places=5)
            self.assertAlmostEqual((m["knee"].translation-m["ankle"].translation).length,.72,places=5)

    def test_final_distance_and_frame_range(self):
        scene,root,legs=self.create()
        pos0=self.evaluated(scene,0,root,legs)[0].translation
        pos1=self.evaluated(scene,48,root,legs)[0].translation
        self.assertAlmostEqual(pos1.x-pos0.x,1.8,places=5)
        self.assertEqual((scene.frame_start,scene.frame_end),(1,49))
        self.assertEqual(scene.render.fps,24)
        self.assertEqual(scene.render.threads,2)

    def test_stance_foot_mesh_corners_on_ground(self):
        scene,root,legs=self.create()
        bpy.context.window.scene=scene
        for index,leg in ((0,"left"),(6,"right"),(18,"left")):
            scene.frame_set(index+1)
            bpy.context.view_layer.update()
            dg=bpy.context.evaluated_depsgraph_get()
            foot=next(o for o in scene.objects if o.name.startswith(f"{leg} horizontal foot"))
            evaluated=foot.evaluated_get(dg)
            lowest=min((evaluated.matrix_world @ vert.co).z for vert in evaluated.data.vertices)
            self.assertAlmostEqual(lowest,0,places=5)

    def test_bounds_and_unreachable_no_scene(self):
        for kw in ({"steps":True},{"steps":1},{"steps":17},{"step_length":.61},
                   {"step_length":float("nan")},{"lift":.0},{"lift":.24},
                   {"frames_per_step":7},{"frames_per_step":49},{"authorized":False}):
            with self.subTest(kw=kw),self.assertRaises(ValueError):
                self.create(**kw)
            self.assertIsNone(bpy.data.scenes.get(walk.SCENE_NAME))
        with self.assertRaises(ValueError):
            walk.solve_leg((0,0,2),(0,0,0))

    def test_bounded_extreme_pose_reachable(self):
        for step in (.15,.60):
            for lift in (.04,.23):
                for i in range(2*48+1):
                    root,targets,_,_=walk.contact_pose(i,2,step,lift,48)
                    for leg,lane in (("left",-walk.LANE),("right",walk.LANE)):
                        angles=walk.solve_leg((root[0],lane,root[2]),targets[leg])
                        self.assertTrue(all(math.isfinite(v) for v in angles))

    def test_existing_startup_scene_unchanged(self):
        startup=bpy.context.scene
        old_objects=[(o.name,tuple(o.location),tuple(o.rotation_euler)) for o in startup.objects]
        old_range=startup.frame_start,startup.frame_end
        scene,_,_=self.create()
        self.assertNotEqual(scene,startup)
        self.assertEqual(old_objects,[(o.name,tuple(o.location),tuple(o.rotation_euler))
                                     for o in startup.objects])
        self.assertEqual(old_range,(startup.frame_start,startup.frame_end))
        self.assertEqual(bpy.context.scene,startup)
        self.assertIsNone(scene.world)

    def test_scene_collision_refused(self):
        self.create()
        with self.assertRaisesRegex(ValueError,"name already exists"):
            self.create()

    def test_existing_output_directory_and_default_no_disk_file(self):
        with tempfile.TemporaryDirectory() as d:
            sentinel=Path(d)/"sentinel"
            sentinel.write_text("intact",encoding="utf-8")
            with self.assertRaisesRegex(ValueError,"must not exist"):
                walk.main(CLI+["--save-blend","--output-dir",d])
            self.assertEqual(sentinel.read_text(encoding="utf-8"),"intact")
            self.assertIsNone(bpy.data.scenes.get(walk.SCENE_NAME))
        walk.main(CLI)
        self.assertEqual(bpy.data.filepath,"")

    def test_real_tiny_pose_preview_difference(self):
        scene,root,legs=self.create()
        walk.make_demo(scene,4,.45)
        with tempfile.TemporaryDirectory() as d:
            directory=Path(d)
            walk.render_demo(scene,directory,12)
            images=[];pixels=[];diff=[]
            try:
                for label in ("contact_start","swing_midpoint","contact_next"):
                    path=directory/f"{label}.png"
                    image=bpy.data.images.load(str(path),check_existing=False)
                    images.append(image)
                    self.assertEqual(tuple(image.size),(96,96))
                    values=list(image.pixels)
                    self.assertEqual(len(values),96*96*4)
                    self.assertTrue(all(math.isfinite(v) for v in values))
                    pixels.append(values)
                for a,b in zip(pixels,pixels[1:]):
                    diff.append(sum(abs(x-y) for i,(x,y) in enumerate(zip(a,b)) if i%4!=3)/(96*96*3))
                self.assertTrue(all(v>.001 for v in diff))
                self.assertLess(sum(p.stat().st_size for p in directory.iterdir()),20*1024*1024)
                self.assertEqual(scene.frame_current,1)
                print("Actual contact/swing/contact RGB differences",diff)
            finally:
                for image in images:
                    bpy.data.images.remove(image)


if __name__=="__main__":
    result=unittest.TextTestRunner(verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(WalkTests))
    if not result.wasSuccessful():
        raise RuntimeError("walk structural or render tests failed")
