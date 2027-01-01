import sys,tempfile,unittest,math
from pathlib import Path
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
import build_motes as m
P=dict(frames=49,count=24,seed=417,lift=.65,drift=.35,radius=.04,authorized=True)
CLI=["--create-blank-test-scene","--frames","49","--count","24","--seed","417","--lift",".65","--drift",".35","--radius",".04"]
class Tests(unittest.TestCase):
    def tearDown(self):
        s=bpy.data.scenes.get(m.SCENE_NAME)
        if s:
            if bpy.context.window.scene==s:bpy.context.window.scene=next(x for x in bpy.data.scenes if x!=s)
            bpy.data.scenes.remove(s)
    def create(self,**kw):return m.build(**{**P,**kw})
    def graph(self,s,f):
        bpy.context.window.scene=s;s.frame_set(f);bpy.context.view_layer.update();return bpy.context.evaluated_depsgraph_get()
    def test_actual_every_frame_positions_visibility_and_bounds(self):
        s,parts,configs=self.create();maxerr=0;active=[]
        for i in range(49):
            dg=self.graph(s,i+1);n=0
            for o,sp in zip(parts,configs):
                e=o.evaluated_get(dg);point,scale,vis=m.pose(i,sp,.65,.35)
                maxerr=max(maxerr,(e.matrix_world.translation-Vector(point)).length)
                self.assertLess((e.matrix_world.translation-Vector(point)).length,1e-5)
                self.assertEqual(not e.hide_render,vis)
                self.assertTrue(all(.05<=v<=1.00001 for v in e.scale))
                self.assertAlmostEqual(e.scale.x,scale,places=5)
                x,y,z=e.matrix_world.translation;start=sp["start"]
                self.assertLessEqual(abs(x-start[0]),.435001);self.assertLessEqual(abs(y-start[1]),.120001)
                self.assertGreaterEqual(z,start[2]-1e-6);self.assertLessEqual(z-start[2],.650001)
                n+=vis
            active.append(n)
        self.assertTrue(min(active)>0);self.assertGreater(max(active),min(active))
        print("Actual maximum particle path error",maxerr,"visible range",min(active),max(active))
    def test_seed_deterministic_and_staggered(self):
        a=m.specs(24,417,49);self.assertEqual(a,m.specs(24,417,49));self.assertNotEqual(a,m.specs(24,418,49))
        self.assertGreater(len({x["birth"] for x in a}),1);self.assertGreater(len({x["death"] for x in a}),1)
    def test_limits_and_independent_animation(self):
        s,parts,configs=self.create()
        self.assertEqual(len(parts),24);self.assertEqual(len({o.animation_data.action.as_pointer() for o in parts}),24)
        self.assertEqual(s.render.threads,2);self.assertEqual(s.cycles.samples,8);self.assertIsNone(s.world)
    def test_invalid_bounds_no_creation(self):
        for kw in ({"frames":23},{"count":41},{"seed":-1},{"lift":1},{"drift":float("nan")},{"radius":.05},{"authorized":False}):
            with self.subTest(kw=kw),self.assertRaises(ValueError):self.create(**kw)
            self.assertIsNone(bpy.data.scenes.get(m.SCENE_NAME))
    def test_startup_and_collision(self):
        old=bpy.context.scene;before=[(o.name,tuple(o.location)) for o in old.objects]
        self.create();self.assertEqual(before,[(o.name,tuple(o.location)) for o in old.objects]);self.assertEqual(old,bpy.context.scene)
        with self.assertRaises(ValueError):self.create()
    def test_existing_directory_refused(self):
        with tempfile.TemporaryDirectory() as x:
            with self.assertRaises(ValueError):m.main(CLI+["--save-blend","--output-dir",x])
            self.assertIsNone(bpy.data.scenes.get(m.SCENE_NAME))
    def test_actual_fixed_camera_render(self):
        s,parts,configs=self.create();m.demo(s)
        with tempfile.TemporaryDirectory() as x:
            root=Path(x);m.render_demo(s,root);ims=[];data=[]
            try:
                for label in ("early","middle","late"):
                    im=bpy.data.images.load(str(root/f"{label}.png"),check_existing=False);ims.append(im)
                    self.assertEqual(tuple(im.size),(96,96));data.append(list(im.pixels))
                diffs=[sum(abs(x-y) for i,(x,y) in enumerate(zip(a,b)) if i%4!=3)/(96*96*3) for a,b in zip(data,data[1:])]
                self.assertTrue(all(v>.001 for v in diffs));self.assertIsNone(s.camera.animation_data)
                self.assertLess(sum(p.stat().st_size for p in root.iterdir()),20*1024*1024)
                print("Actual fixed-camera mote RGB differences",diffs)
            finally:
                for im in ims:bpy.data.images.remove(im)
if __name__=="__main__":
    r=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    if not r.wasSuccessful():raise RuntimeError("mote tests failed")
