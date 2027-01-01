import math,sys,tempfile,unittest
from pathlib import Path
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
import build_fall as b
P=dict(frames=49,start_clearance=1.4,leaf_length=.44,drift=.65,turns=1,authorized=True)
CLI=["--create-blank-test-scene","--frames","49","--start-clearance","1.4","--leaf-length",".44","--drift",".65","--turns","1"]
class Tests(unittest.TestCase):
    def tearDown(self):
        s=bpy.data.scenes.get(b.SCENE_NAME)
        if s:
            if bpy.context.window.scene==s:bpy.context.window.scene=next(x for x in bpy.data.scenes if x!=s)
            bpy.data.scenes.remove(s)
    def create(self,**kw):return b.build(**{**P,**kw})
    def graph(self,s,f):
        bpy.context.window.scene=s;s.frame_set(f);bpy.context.view_layer.update();return bpy.context.evaluated_depsgraph_get()
    def test_actual_every_frame_clearance_and_rigid_shape(self):
        s,leaf,floor,rows=self.create();err=0;gaps=[];d0=(leaf.data.vertices[0].co-leaf.data.vertices[-1].co).length
        for f,(loc,angles,gap) in enumerate(rows,1):
            dg=self.graph(s,f);o=leaf.evaluated_get(dg);ww=[o.matrix_world @ v.co for v in o.data.vertices]
            actual=min(v.z for v in ww);err=max(err,abs(actual-gap));gaps.append(actual)
            self.assertAlmostEqual(actual,gap,places=5);self.assertGreaterEqual(actual,-1e-6)
            self.assertAlmostEqual((ww[0]-ww[-1]).length,d0,places=5)
            self.assertLess((o.matrix_world.translation-Vector(loc)).length,1e-5)
        self.assertAlmostEqual(gaps[0],1.4,places=5);self.assertAlmostEqual(gaps[-1],0,places=5)
        self.assertTrue(all(b<=a+1e-6 for a,b in zip(gaps,gaps[1:])))
        print("Actual max floor clearance error",err)
    def test_actual_rotation_and_drift(self):
        s,leaf,floor,rows=self.create()
        angles=[];positions=[]
        for f in (1,13,25,37,49):
            dg=self.graph(s,f);o=leaf.evaluated_get(dg);angles.append(o.matrix_world.to_quaternion())
            positions.append(o.matrix_world.translation.copy())
        self.assertGreater(angles[0].rotation_difference(angles[2]).angle,2)
        self.assertAlmostEqual(positions[-1].x-positions[0].x,.65,places=5)
        self.assertAlmostEqual(positions[-1].y,0,places=5)
        self.assertAlmostEqual(leaf.rotation_euler.x,math.tau,places=5)
    def test_bounded_extreme_pose_analytic(self):
        for length in (.2,.55):
            vv,_=b.shape(length)
            for clearance in (.6,2.2):
                for turns in (1,2):
                    rows=[b.pose(i/120,clearance,.85,turns,vv) for i in range(121)]
                    self.assertTrue(all(p[2]>=0 and abs(p[0][1])<=.130001 for p in rows))
    def test_independent_geometry_and_limits(self):
        s,leaf,floor,rows=self.create()
        self.assertIsNone(leaf.data.shape_keys);self.assertIsNotNone(leaf.animation_data.action)
        self.assertIsNone(floor.animation_data);self.assertEqual(s.render.threads,2)
        self.assertIsNone(s.world);self.assertEqual(s.frame_end,49)
    def test_invalid_bounds_and_unauthorized_no_scene(self):
        for kw in ({"frames":23},{"start_clearance":.5},{"leaf_length":.56},{"drift":float("nan")},{"turns":3},{"authorized":False}):
            with self.subTest(kw=kw),self.assertRaises(ValueError):self.create(**kw)
            self.assertIsNone(bpy.data.scenes.get(b.SCENE_NAME))
    def test_startup_unchanged_and_collision(self):
        old=bpy.context.scene;before=[(o.name,tuple(o.location)) for o in old.objects]
        self.create();self.assertEqual(before,[(o.name,tuple(o.location)) for o in old.objects]);self.assertEqual(old,bpy.context.scene)
        with self.assertRaises(ValueError):self.create()
    def test_existing_directory_refused(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):b.main(CLI+["--save-blend","--output-dir",d])
            self.assertIsNone(bpy.data.scenes.get(b.SCENE_NAME))
    def test_actual_fixed_camera_motion(self):
        s,leaf,floor,rows=self.create();b.demo(s,1.4,.65)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);b.render_demo(s,root);ims=[];data=[]
            try:
                for label in ("airborne","tumbling","grounded"):
                    im=bpy.data.images.load(str(root/f"{label}.png"),check_existing=False);ims.append(im)
                    self.assertEqual(tuple(im.size),(96,96));data.append(list(im.pixels))
                diffs=[sum(abs(x-y) for i,(x,y) in enumerate(zip(a,b)) if i%4!=3)/(96*96*3) for a,b in zip(data,data[1:])]
                self.assertTrue(all(v>.001 for v in diffs));self.assertIsNone(s.camera.animation_data)
                self.assertLess(sum(p.stat().st_size for p in root.iterdir()),20*1024*1024)
                print("Actual airborne/tumble/grounded RGB differences",diffs)
            finally:
                for im in ims:bpy.data.images.remove(im)
if __name__=="__main__":
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    if not result.wasSuccessful():raise RuntimeError("fall tests failed")
