import math,sys,tempfile,unittest
from pathlib import Path
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
import build_bend as b
P=dict(frames=49,length=1.1,max_angle=35,cycles=1,leaf_span=.36,authorized=True)
CLI=["--create-blank-test-scene","--frames","49","--length","1.1","--max-angle","35","--cycles","1","--leaf-span",".36"]
class Tests(unittest.TestCase):
    def tearDown(self):
        s=bpy.data.scenes.get(b.SCENE_NAME)
        if s:
            if bpy.context.window.scene==s:bpy.context.window.scene=next(x for x in bpy.data.scenes if x!=s)
            bpy.data.scenes.remove(s)
    def create(self,**kw):return b.build(**{**P,**kw})
    def graph(self,s,f):
        bpy.context.window.scene=s;s.frame_set(f);bpy.context.view_layer.update();return bpy.context.evaluated_depsgraph_get()
    def test_actual_evaluated_stem_fixed_base_arc_length(self):
        s,stem,leaves,roots,ground,angles=self.create();worst=0;err=0;tips=[]
        for f,a in enumerate(angles,1):
            dg=self.graph(s,f);e=stem.evaluated_get(dg);vv=[e.matrix_world @ v.co for v in e.data.vertices]
            centers=[sum(vv[i*b.SIDES:(i+1)*b.SIDES],Vector())/b.SIDES for i in range(b.RINGS)]
            self.assertLess((centers[0]-Vector((0,0,b.BASE_Z))).length,1e-6)
            length=sum((q-p).length for p,q in zip(centers,centers[1:]))
            worst=max(worst,abs(length-1.1));self.assertLess(abs(length-1.1),.001)
            for i,v in enumerate(centers):
                err=max(err,(v-b.center(i/(b.RINGS-1),1.1,a)).length)
                self.assertLess((v-b.center(i/(b.RINGS-1),1.1,a)).length,1e-5)
            tips.append(centers[-1].x)
        self.assertGreater(max(tips),.12);self.assertLess(min(tips),-.12)
        self.assertAlmostEqual(tips[0],0,places=5);self.assertAlmostEqual(tips[-1],0,places=5)
        print("Actual max stem center error",err,"arc discretization error",worst,"tip range",min(tips),max(tips))
    def test_actual_attached_leaf_bases_and_tangent_every_frame(self):
        s,stem,leaves,roots,ground,angles=self.create();err=0
        for f,a in enumerate(angles,1):
            dg=self.graph(s,f)
            for hinge,flutter,leaf,side,frac in leaves:
                h=hinge.evaluated_get(dg).matrix_world;actual=leaf.evaluated_get(dg).matrix_world @ leaf.data.vertices[0].co
                expected=b.center(frac,1.1,a)
                err=max(err,(actual-expected).length)
                self.assertLess((actual-expected).length,1e-5)
                self.assertLess((h.translation-expected).length,1e-5)
                self.assertGreater((h.to_quaternion()@Vector((0,0,1))).dot(b.tangent(frac,a)),.999999)
        print("Actual maximum leaf attachment error",err)
    def test_fixed_roots_and_no_growth(self):
        s,stem,leaves,roots,ground,angles=self.create()
        def root_snapshot(f):
            dg=self.graph(s,f)
            return [(tuple(o.evaluated_get(dg).matrix_world.translation),tuple(tuple(p.co) for p in o.data.splines[0].points)) for o in roots]
        self.assertEqual(root_snapshot(1),root_snapshot(25));self.assertEqual(root_snapshot(1),root_snapshot(49))
        self.assertTrue(all(o.animation_data is None for o in roots))
        self.assertEqual(len(stem.data.shape_keys.key_blocks),49);self.assertEqual(s.render.threads,2)
    def test_invalid_bounds_no_creation(self):
        for kw in ({"frames":23},{"length":.6},{"max_angle":43},{"cycles":4},{"leaf_span":float("nan")},{"authorized":False}):
            with self.subTest(kw=kw),self.assertRaises(ValueError):self.create(**kw)
            self.assertIsNone(bpy.data.scenes.get(b.SCENE_NAME))
    def test_startup_scene_unchanged_and_collision(self):
        old=bpy.context.scene;before=[(o.name,tuple(o.location)) for o in old.objects]
        self.create();self.assertEqual(before,[(o.name,tuple(o.location)) for o in old.objects]);self.assertEqual(old,bpy.context.scene)
        with self.assertRaises(ValueError):self.create()
    def test_existing_output_directory_refused(self):
        with tempfile.TemporaryDirectory() as x:
            with self.assertRaises(ValueError):b.main(CLI+["--save-blend","--output-dir",x])
            self.assertIsNone(bpy.data.scenes.get(b.SCENE_NAME))
    def test_actual_fixed_camera_wind_poses(self):
        s,stem,leaves,roots,ground,angles=self.create();b.demo(s,1.1,.36)
        with tempfile.TemporaryDirectory() as x:
            directory=Path(x);b.render_demo(s,angles,directory);ims=[];data=[]
            try:
                for label in ("neutral","positive","negative"):
                    im=bpy.data.images.load(str(directory/f"{label}.png"),check_existing=False);ims.append(im)
                    self.assertEqual(tuple(im.size),(96,96));data.append(list(im.pixels))
                diffs=[sum(abs(a-b) for i,(a,b) in enumerate(zip(x,y)) if i%4!=3)/(96*96*3) for x,y in zip(data,data[1:])]
                self.assertTrue(all(v>.001 for v in diffs));self.assertIsNone(s.camera.animation_data)
                self.assertLess(sum(p.stat().st_size for p in directory.iterdir()),20*1024*1024)
                print("Actual neutral/positive/negative RGB differences",diffs)
            finally:
                for im in ims:bpy.data.images.remove(im)
if __name__=="__main__":
    r=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    if not r.wasSuccessful():raise RuntimeError("bend tests failed")
