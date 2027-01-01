import math,sys,tempfile,unittest
from pathlib import Path
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
import build_contact as c
P=dict(frames=49,radius=.24,flatten=.45,rebound=.20,authorized=True)
CLI=["--create-blank-test-scene","--frames","49","--radius",".24","--flatten",".45","--rebound",".20"]

class Tests(unittest.TestCase):
    def tearDown(self):
        s=bpy.data.scenes.get(c.SCENE_NAME)
        if s:
            if bpy.context.window.scene==s:bpy.context.window.scene=next(x for x in bpy.data.scenes if x!=s)
            bpy.data.scenes.remove(s)
    def create(self,**kw):return c.build(**{**P,**kw})
    def graph(self,s,f):
        bpy.context.window.scene=s;s.frame_set(f);bpy.context.view_layer.update()
        return bpy.context.evaluated_depsgraph_get()
    def vertices(self,o,dg):
        e=o.evaluated_get(dg);return [e.matrix_world @ v.co for v in e.data.vertices]
    def test_actual_contact_flatten_rebound(self):
        s,d,r,p=self.create();heights=[];widths=[];error=0
        for f in range(1,50):
            dg=self.graph(s,f);vv=self.vertices(d,dg);h,z,clear=c.pose((f-1)/48,.45,.20)
            low=min(v.z for v in vv);error=max(error,abs(low-clear))
            self.assertAlmostEqual(low,clear,places=5)
            eo=d.evaluated_get(dg);self.assertAlmostEqual(math.prod(eo.scale),1,places=5)
            heights.append(low);widths.append(max(v.x for v in vv)-min(v.x for v in vv))
        self.assertLess(error,1e-5);self.assertGreater(widths[12],widths[0]*1.4)
        self.assertGreater(max(heights),.19);self.assertAlmostEqual(heights[-1],0,places=5)
        print("Measured contact error",error,"maximum rebound",max(heights))
    def test_ring_expands(self):
        s,d,r,p=self.create()
        a=self.vertices(r,self.graph(s,1));b=self.vertices(r,self.graph(s,49))
        self.assertGreater(max(v.x for v in b),3*max(v.x for v in a))
    def test_independent_actions_and_limits(self):
        s,d,r,p=self.create()
        self.assertNotEqual(d.animation_data.action,r.animation_data.action)
        self.assertEqual(s.render.threads,2);self.assertEqual(s.cycles.samples,8)
        self.assertIsNone(s.world);self.assertEqual(len(s.objects),3)
    def test_bad_parameters_no_scene(self):
        for kw in ({"frames":23},{"frames":121},{"radius":.07},{"flatten":.9},
                   {"rebound":float("nan")},{"authorized":False}):
            with self.subTest(kw=kw),self.assertRaises(ValueError):self.create(**kw)
            self.assertIsNone(bpy.data.scenes.get(c.SCENE_NAME))
    def test_fresh_scene_and_collision(self):
        old=bpy.context.scene;objects=[(o.name,tuple(o.location)) for o in old.objects]
        self.create();self.assertEqual(objects,[(o.name,tuple(o.location)) for o in old.objects])
        self.assertEqual(old,bpy.context.scene)
        with self.assertRaises(ValueError):self.create()
    def test_existing_directory_refused(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):c.main(CLI+["--save-blend","--output-dir",d])
            self.assertIsNone(bpy.data.scenes.get(c.SCENE_NAME))
    def test_real_fixed_camera_renders(self):
        s,d,r,p=self.create();c.demo(s,.24,.20)
        with tempfile.TemporaryDirectory() as x:
            root=Path(x);c.render_demo(s,root);pixels=[];images=[]
            try:
                for name in ("contact","flattened","rebound"):
                    im=bpy.data.images.load(str(root/f"{name}.png"),check_existing=False)
                    images.append(im);self.assertEqual(tuple(im.size),(96,96));pixels.append(list(im.pixels))
                diffs=[sum(abs(x-y) for i,(x,y) in enumerate(zip(a,b)) if i%4!=3)/(96*96*3)
                       for a,b in zip(pixels,pixels[1:])]
                self.assertTrue(all(v>.001 for v in diffs));self.assertIsNone(s.camera.animation_data)
                self.assertLess(sum(p.stat().st_size for p in root.iterdir()),20*1024*1024)
                print("Actual contact/flatten/rebound RGB differences",diffs)
            finally:
                for im in images:bpy.data.images.remove(im)
if __name__=="__main__":
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    if not result.wasSuccessful():raise RuntimeError("contact tests failed")
