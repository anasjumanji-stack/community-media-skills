import sys,tempfile,unittest
from pathlib import Path
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
import build_clouds as c
P=dict(frames=49,layers=3,base_drift=.55,altitude_gap=.65,authorized=True)
CLI=["--create-blank-test-scene","--frames","49","--layers","3","--base-drift",".55","--altitude-gap",".65"]
class Tests(unittest.TestCase):
    def tearDown(self):
        s=bpy.data.scenes.get(c.SCENE_NAME)
        if s:
            if bpy.context.window.scene==s:bpy.context.window.scene=next(x for x in bpy.data.scenes if x!=s)
            bpy.data.scenes.remove(s)
    def create(self,**kw):return c.build(**{**P,**kw})
    def graph(self,s,f):
        bpy.context.window.scene=s;s.frame_set(f);bpy.context.view_layer.update();return bpy.context.evaluated_depsgraph_get()
    def test_actual_each_frame_and_relative_displacement(self):
        s,clouds=self.create();maxerr=0;actual=[]
        for i in range(49):
            dg=self.graph(s,i+1);frames=[]
            for j,o in enumerate(clouds):
                p=o.evaluated_get(dg).matrix_world.translation
                expected=Vector(c.layer_pose(i,49,j,.55,.65))
                maxerr=max(maxerr,(p-expected).length);self.assertLess((p-expected).length,1e-5)
                frames.append(p.copy())
            actual.append(frames)
        moves=[b.x-a.x for a,b in zip(actual[0],actual[-1])]
        for j,v in enumerate(moves):self.assertAlmostEqual(v,.55*(1+.45*j),places=5)
        self.assertTrue(all(b>a for a,b in zip(moves,moves[1:])))
        self.assertTrue(all(abs(row[j].z-actual[0][j].z)<1e-6 for row in actual for j in range(3)))
        print("Actual cloud layer displacements",moves,"max error",maxerr)
    def test_independent_mesh_and_actions(self):
        s,clouds=self.create()
        self.assertEqual(len({o.data.as_pointer() for o in clouds}),3)
        self.assertEqual(len({o.animation_data.action.as_pointer() for o in clouds}),3)
        self.assertTrue(all(len(o.data.vertices)>100 for o in clouds))
        self.assertEqual(s.render.threads,2);self.assertEqual(s.frame_end,49)
    def test_invalid_bounds_no_creation(self):
        for kw in ({"frames":23},{"layers":1},{"base_drift":.9},{"altitude_gap":float("nan")},{"authorized":False}):
            with self.subTest(kw=kw),self.assertRaises(ValueError):self.create(**kw)
            self.assertIsNone(bpy.data.scenes.get(c.SCENE_NAME))
    def test_startup_scene_unchanged_and_collision(self):
        old=bpy.context.scene;before=[(o.name,tuple(o.location)) for o in old.objects]
        self.create();self.assertEqual(before,[(o.name,tuple(o.location)) for o in old.objects]);self.assertEqual(old,bpy.context.scene)
        with self.assertRaises(ValueError):self.create()
    def test_existing_folder_refused(self):
        with tempfile.TemporaryDirectory() as x:
            with self.assertRaises(ValueError):c.main(CLI+["--save-blend","--output-dir",x])
            self.assertIsNone(bpy.data.scenes.get(c.SCENE_NAME))
    def test_actual_fixed_camera_render(self):
        s,clouds=self.create();c.demo(s,3,.55,.65)
        with tempfile.TemporaryDirectory() as x:
            root=Path(x);c.render_demo(s,root);ims=[];data=[]
            try:
                for label in ("start","middle","end"):
                    im=bpy.data.images.load(str(root/f"{label}.png"),check_existing=False);ims.append(im)
                    self.assertEqual(tuple(im.size),(96,96));data.append(list(im.pixels))
                diff=[sum(abs(a-b) for i,(a,b) in enumerate(zip(x,y)) if i%4!=3)/(96*96*3) for x,y in zip(data,data[1:])]
                self.assertTrue(all(v>.001 for v in diff));self.assertIsNone(s.camera.animation_data)
                self.assertLess(sum(p.stat().st_size for p in root.iterdir()),20*1024*1024)
                print("Actual cloud frame RGB differences",diff)
            finally:
                for im in ims:bpy.data.images.remove(im)
if __name__=="__main__":
    r=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    if not r.wasSuccessful():raise RuntimeError("cloud tests failed")
