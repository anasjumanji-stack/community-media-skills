"""Run with background factory-startup Blender and --python-exit-code 2."""
import math
import sys
sys.dont_write_bytecode = True
import tempfile
import unittest
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
import build_growth as growth

PARAMS=dict(frames=73,height=1.6,leaf_span=.65,authorized=True)
CLI=["--create-blank-test-scene","--frames","73","--height","1.6","--leaf-span",".65"]


class GrowthTests(unittest.TestCase):
    def tearDown(self):
        scene=bpy.data.scenes.get(growth.SCENE_NAME)
        if scene:
            if bpy.context.window.scene==scene:
                bpy.context.window.scene=next(s for s in bpy.data.scenes if s!=scene)
            bpy.data.scenes.remove(scene)

    def create(self,**kwargs):
        return growth.build_growth(**{**PARAMS,**kwargs})

    def graph(self,scene,frame):
        bpy.context.window.scene=scene
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        return bpy.context.evaluated_depsgraph_get()

    def verts(self,obj,dg,world=True):
        eo=obj.evaluated_get(dg)
        mesh=eo.to_mesh()
        try:
            return [eo.matrix_world @ v.co if world else v.co.copy() for v in mesh.vertices]
        finally:
            eo.to_mesh_clear()

    def test_actual_stem_geometry_emerges_and_grows(self):
        scene,stem,seed,leaves=self.create()
        maxima=[];minima=[]
        for f in (1,19,37,55,73):
            vv=self.verts(stem,self.graph(scene,f))
            maxima.append(max(v.z for v in vv))
            minima.append(min(v.z for v in vv))
        self.assertLess(maxima[0],0)
        self.assertGreater(maxima[2],.4)
        self.assertAlmostEqual(maxima[-1],1.6,places=5)
        self.assertTrue(all(a<=b for a,b in zip(maxima,maxima[1:])))
        self.assertTrue(all(abs(z-growth.BASE_Z)<1e-5 for z in minima))
        print("Evaluated stem max Z",maxima)

    def test_actual_leaf_mesh_unfolds_not_only_camera(self):
        scene,stem,seed,leaves=self.create()
        for hinge,leaf,shape,side,fraction in leaves.values():
            before=self.verts(leaf,self.graph(scene,1),world=False)
            after=self.verts(leaf,self.graph(scene,73),world=False)
            self.assertEqual(len(before),len(after))
            xd0=max(v.x for v in before)-min(v.x for v in before)
            xd1=max(v.x for v in after)-min(v.x for v in after)
            yd0=max(v.y for v in before)-min(v.y for v in before)
            yd1=max(v.y for v in after)-min(v.y for v in after)
            self.assertGreater(xd1,xd0*3)
            self.assertGreater(yd1,yd0*3)
            self.assertGreater(max((a-b).length for a,b in zip(before,after)),.2)

    def test_leaf_hinge_follows_stem_and_actual_world_leaves_grow(self):
        scene,stem,seed,leaves=self.create()
        for hinge,leaf,shape,side,fraction in leaves.values():
            start=self.verts(leaf,self.graph(scene,1))
            end=self.verts(leaf,self.graph(scene,73))
            self.assertGreater(max(v.z for v in end),.5)
            self.assertGreater(max(v.x for v in end)-min(v.x for v in end),
                               10*(max(v.x for v in start)-min(v.x for v in start)))
            expected=growth.stem_center(fraction,1.6)
            self.assertLess((hinge.evaluated_get(self.graph(scene,73)).matrix_world.translation-expected).length,1e-5)

    def test_seed_halves_separate_and_rotate(self):
        scene,stem,seed,leaves=self.create()
        dg=self.graph(scene,1)
        a,b=[h.evaluated_get(dg).matrix_world.copy() for _,h,_ in seed]
        dg=self.graph(scene,73)
        c,d=[h.evaluated_get(dg).matrix_world.copy() for _,h,_ in seed]
        self.assertGreater((c.translation-d.translation).length,(a.translation-b.translation).length+.20)
        self.assertGreater(abs(a.to_euler().y-c.to_euler().y),.5)

    def test_distinct_keyframes_and_fixed_scene_limits(self):
        scene,stem,seed,leaves=self.create()
        keys=stem.data.shape_keys
        self.assertEqual(len(keys.animation_data.action.fcurves[0].keyframe_points),73)
        for hinge,leaf,shape,side,fraction in leaves.values():
            self.assertIsNotNone(hinge.animation_data.action)
            self.assertIsNotNone(leaf.data.shape_keys.animation_data.action)
            self.assertEqual(len(leaf.data.shape_keys.animation_data.action.fcurves[0].keyframe_points),73)
        self.assertEqual(scene.render.threads,2)
        self.assertEqual(scene.cycles.device,'CPU')
        self.assertEqual(scene.frame_end,73)
        self.assertIsNone(scene.world)
        self.assertIsNone(scene.camera)

    def test_invalid_input_rejected_before_creation(self):
        for kw in ({"frames":True},{"frames":23},{"frames":241},{"height":.74},
                   {"height":2.51},{"height":float("nan")},{"leaf_span":.19},
                   {"leaf_span":1.01},{"authorized":False}):
            with self.subTest(kw=kw),self.assertRaises(ValueError):
                self.create(**kw)
            self.assertIsNone(bpy.data.scenes.get(growth.SCENE_NAME))

    def test_original_scene_unchanged(self):
        old=bpy.context.scene
        positions=[(o.name,tuple(o.location)) for o in old.objects]
        frame_range=old.frame_start,old.frame_end
        world,camera=old.world,old.camera
        self.create()
        self.assertEqual(positions,[(o.name,tuple(o.location)) for o in old.objects])
        self.assertEqual(frame_range,(old.frame_start,old.frame_end))
        self.assertEqual(world,old.world)
        self.assertEqual(camera,old.camera)
        self.assertEqual(bpy.context.scene,old)

    def test_name_collision_rejected(self):
        self.create()
        with self.assertRaisesRegex(ValueError,"name already exists"):
            self.create()

    def test_output_directory_existing_refused_and_default_no_file(self):
        with tempfile.TemporaryDirectory() as d:
            sentinel=Path(d)/"untouched"
            sentinel.write_text("synthetic sentinel",encoding="utf-8")
            with self.assertRaisesRegex(ValueError,"must not exist"):
                growth.main(CLI+["--save-blend","--output-dir",d])
            self.assertEqual(sentinel.read_text(encoding="utf-8"),"synthetic sentinel")
            self.assertIsNone(bpy.data.scenes.get(growth.SCENE_NAME))
        growth.main(CLI)
        self.assertEqual(bpy.data.filepath,"")

    def test_actual_fixed_camera_preview_difference(self):
        scene,stem,seed,leaves=self.create()
        growth.make_demo(scene,1.6,.65)
        camera_matrix=scene.camera.matrix_basis.copy()
        with tempfile.TemporaryDirectory() as d:
            directory=Path(d)
            growth.render_demo(scene,directory)
            images=[];pixels=[];diff=[]
            try:
                for label in ("seed_start","emergence_midpoint","unfolded_end"):
                    path=directory/f"{label}.png"
                    image=bpy.data.images.load(str(path),check_existing=False)
                    images.append(image)
                    self.assertEqual(tuple(image.size),(96,96))
                    values=list(image.pixels)
                    self.assertTrue(all(math.isfinite(v) for v in values))
                    pixels.append(values)
                for a,b in zip(pixels,pixels[1:]):
                    diff.append(sum(abs(x-y) for i,(x,y) in enumerate(zip(a,b)) if i%4!=3)/(96*96*3))
                self.assertTrue(all(v>.001 for v in diff))
                self.assertLess(sum(p.stat().st_size for p in directory.iterdir()),20*1024*1024)
                self.assertEqual(scene.camera.matrix_basis,camera_matrix)
                self.assertEqual(scene.frame_current,1)
                self.assertIsNone(scene.camera.animation_data)
                print("Actual fixed-camera seed/emergence/unfolding RGB differences",diff)
            finally:
                for image in images:
                    bpy.data.images.remove(image)


if __name__=="__main__":
    result=unittest.TextTestRunner(verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(GrowthTests))
    if not result.wasSuccessful():
        raise RuntimeError("plant growth tests failed")
