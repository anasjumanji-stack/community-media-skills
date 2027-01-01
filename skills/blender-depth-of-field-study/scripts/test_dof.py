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
import build_dof as dof

PARAMS=dict(near_distance=1,middle_distance=2.5,far_distance=5,lens_mm=50,
            f_stop=.35,authorized=True)
CLI=["--create-blank-test-scene","--near-distance","1","--middle-distance","2.5",
     "--far-distance","5","--lens-mm","50","--f-stop",".35"]


class DofTests(unittest.TestCase):
    def tearDown(self):
        scene=bpy.data.scenes.get(dof.SCENE_NAME)
        if scene:
            if bpy.context.window.scene==scene:
                bpy.context.window.scene=next(s for s in bpy.data.scenes if s!=scene)
            bpy.data.scenes.remove(scene)

    def create(self,**kwargs):
        return dof.build_study(**{**PARAMS,**kwargs})

    def test_actual_camera_optical_settings(self):
        scene,camera,subjects=self.create()
        self.assertTrue(camera.data.dof.use_dof)
        self.assertIsNone(camera.data.dof.focus_object)
        self.assertAlmostEqual(camera.data.dof.focus_distance,1)
        self.assertAlmostEqual(camera.data.dof.aperture_fstop,.35)
        self.assertAlmostEqual(camera.data.lens,50)
        self.assertEqual(camera.data.type,'PERSP')
        self.assertEqual(camera.data.sensor_fit,'HORIZONTAL')
        axis=camera.rotation_euler.to_quaternion()@Vector((0,0,-1))
        self.assertGreater(axis.dot(Vector((0,1,0))),.999999)
        self.assertEqual(scene.camera,camera)

    def test_actual_depth_geometry_and_equal_angular_width(self):
        scene,camera,subjects=self.create()
        self.assertEqual(set(subjects),{"near","middle","far"})
        for label,depth in (("near",1),("middle",2.5),("far",5)):
            vv=[v.co for v in subjects[label].data.vertices]
            self.assertTrue(all(abs(v.y-depth)<1e-6 for v in vv))
            xmin,xmax=min(v.x for v in vv),max(v.x for v in vv)
            actual=(xmax-xmin)/(depth*dof.SENSOR_WIDTH/50)
            self.assertAlmostEqual(actual,dof.BOARD_FRACTION,places=5)
            center=(xmin+xmax)/2/(depth*dof.SENSOR_WIDTH/50)+.5
            self.assertAlmostEqual(center,dof.CENTERS[label],places=5)
            self.assertEqual([p.material_index for p in subjects[label].data.polygons],[0,1]*3)

    def test_fixed_render_limits(self):
        scene,camera,subjects=self.create()
        self.assertEqual(scene.render.threads,2)
        self.assertEqual(scene.cycles.device,'CPU')
        self.assertEqual(scene.cycles.samples,32)
        self.assertEqual((scene.render.resolution_x,scene.render.resolution_y),(144,96))
        self.assertIsNone(scene.world)
        self.assertEqual(len(scene.objects),4)

    def test_edge_proxy_uniform_and_alternating(self):
        w,h=dof.WIDTH,dof.HEIGHT
        uniform=[.3,.3,.3,1]*(w*h)
        self.assertEqual(dof.edge_proxies(uniform,w,h),dict.fromkeys(dof.CENTERS,0.0))
        alternating=[]
        for y in range(h):
            for x in range(w):
                c=x%2
                alternating.extend([c,c,c,1])
        result=dof.edge_proxies(alternating,w,h)
        for v in result.values():self.assertAlmostEqual(v,1)

    def test_invalid_geometry_and_authorization(self):
        for kwargs in ({"near_distance":.5},{"far_distance":11},{"middle_distance":1.05},
                       {"far_distance":2},{"near_distance":True},{"lens_mm":24},
                       {"lens_mm":float("nan")},{"f_stop":.19},{"f_stop":17},
                       {"authorized":False}):
            with self.subTest(kwargs=kwargs),self.assertRaises(ValueError):
                self.create(**kwargs)
            self.assertIsNone(bpy.data.scenes.get(dof.SCENE_NAME))

    def test_startup_scene_unchanged(self):
        old=bpy.context.scene
        before=[(o.name,tuple(o.location),o.type) for o in old.objects]
        camera,world,engine=old.camera,old.world,old.render.engine
        self.create()
        self.assertEqual(before,[(o.name,tuple(o.location),o.type) for o in old.objects])
        self.assertEqual((camera,world,engine),(old.camera,old.world,old.render.engine))
        self.assertEqual(old,bpy.context.scene)

    def test_duplicate_scene_refused(self):
        self.create()
        with self.assertRaisesRegex(ValueError,"name already exists"):
            self.create()

    def test_existing_directory_refused_and_default_no_save(self):
        with tempfile.TemporaryDirectory() as d:
            sentinel=Path(d)/"synthetic.txt"
            sentinel.write_text("untouched",encoding="utf-8")
            with self.assertRaisesRegex(ValueError,"must not exist"):
                dof.main(CLI+["--save-blend","--output-dir",d])
            self.assertEqual(sentinel.read_text(),"untouched")
            self.assertIsNone(bpy.data.scenes.get(dof.SCENE_NAME))
        dof.main(CLI)
        self.assertEqual(bpy.data.filepath,"")

    def test_actual_near_and_far_focus_measurement(self):
        scene,camera,subjects=self.create()
        before=camera.matrix_basis.copy()
        focus=camera.data.dof.focus_distance
        lens=camera.data.lens
        aperture=camera.data.dof.aperture_fstop
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            measured=dof.compare_render(scene,camera,1,5,root)
            near,far=measured["near_focus"],measured["far_focus"]
            # Controlled example expectation, not a claim for all user combinations.
            self.assertGreater(near["near"],far["near"]*2)
            self.assertGreater(far["far"],near["far"]*2)
            self.assertTrue(all(math.isfinite(v) for row in measured.values() for v in row.values()))
            self.assertEqual(camera.matrix_basis,before)
            self.assertAlmostEqual(camera.data.dof.focus_distance,focus)
            self.assertAlmostEqual(camera.data.lens,lens)
            self.assertAlmostEqual(camera.data.dof.aperture_fstop,aperture)
            self.assertEqual(len(list(root.glob("*.png"))),2)
            self.assertLess(sum(p.stat().st_size for p in root.iterdir()),20*1024*1024)
            print("Actual synthetic near/far focus edge proxies",measured)


if __name__=="__main__":
    result=unittest.TextTestRunner(verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(DofTests))
    if not result.wasSuccessful():
        raise RuntimeError("depth study tests failed")
