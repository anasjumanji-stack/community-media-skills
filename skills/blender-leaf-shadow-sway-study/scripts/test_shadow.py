import math,sys,tempfile,unittest
from pathlib import Path
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
import build_shadow as sh
P=dict(frames=49,count=5,leaf_span=.42,max_angle=35,cycles=1,authorized=True)
CLI=["--create-blank-test-scene","--frames","49","--count","5","--leaf-span",".42","--max-angle","35","--oscillations","1"]
class Tests(unittest.TestCase):
    def tearDown(self):
        s=bpy.data.scenes.get(sh.SCENE_NAME)
        if s:
            if bpy.context.window.scene==s:bpy.context.window.scene=next(x for x in bpy.data.scenes if x!=s)
            bpy.data.scenes.remove(s)
    def create(self,**kw):return sh.build(**{**P,**kw})
    def graph(self,s,f):
        bpy.context.window.scene=s;s.frame_set(f);bpy.context.view_layer.update();return bpy.context.evaluated_depsgraph_get()
    def test_actual_leaf_anchor_and_tip_displacement(self):
        s,foliage,branch,receiver,light,camera=self.create();bases=[];tips=[]
        for f in range(1,50):
            dg=self.graph(s,f);bb=[];tt=[]
            for hinge,leaf in foliage:
                eh=hinge.evaluated_get(dg);el=leaf.evaluated_get(dg)
                base=el.matrix_world @ leaf.data.vertices[0].co;tip=el.matrix_world @ leaf.data.vertices[-1].co
                self.assertLess((base-eh.matrix_world.translation).length,1e-6)
                self.assertAlmostEqual((tip-base).length,(leaf.data.vertices[-1].co-leaf.data.vertices[0].co).length,places=5)
                bb.append(base);tt.append(tip)
            bases.append(bb);tips.append(tt)
        self.assertTrue(all((a-b).length<1e-6 for group in bases for a,b in zip(group,bases[0])))
        maxmove=max((x-y).length for i in range(5) for x in [row[i] for row in tips] for y in [row[i] for row in tips])
        self.assertGreater(maxmove,.25)
        print("Maximum actual leaf-tip displacement",maxmove)
    def test_light_camera_receiver_and_branch_fixed(self):
        s,foliage,branch,receiver,light,camera=self.create()
        objs=(branch,receiver,light,camera)
        snapshots=[]
        for f in (1,13,25,37,49):
            dg=self.graph(s,f);snapshots.append([o.evaluated_get(dg).matrix_world.copy() for o in objs])
        self.assertTrue(all(group==snapshots[0] for group in snapshots))
        self.assertTrue(all(o.animation_data is None for o in objs))
        self.assertEqual(light.data.type,"SUN");self.assertEqual(s.render.threads,2)
    def test_proxy_uniform_receiver_and_dark_patch(self):
        px=[.6,.6,.6,1]*(96*96)
        self.assertEqual(sh.shadow_proxy(px,96,96)["darkness_weight"],0)
        for x in range(60,65):
            for y in range(30,35):
                p=(y*96+x)*4;px[p:p+3]=[.1]*3
        result=sh.shadow_proxy(px,96,96)
        self.assertGreater(result["darkness_weight"],0)
        self.assertAlmostEqual(result["centroid_x"],62,places=5)
        self.assertAlmostEqual(result["centroid_y"],32,places=5)
    def test_invalid_bounds_no_creation(self):
        for kw in ({"frames":23},{"count":2},{"leaf_span":.51},{"max_angle":float("nan")},{"cycles":3},{"authorized":False}):
            with self.subTest(kw=kw),self.assertRaises(ValueError):self.create(**kw)
            self.assertIsNone(bpy.data.scenes.get(sh.SCENE_NAME))
    def test_startup_unchanged_and_collision(self):
        old=bpy.context.scene;before=[(o.name,tuple(o.location)) for o in old.objects]
        self.create();self.assertEqual(before,[(o.name,tuple(o.location)) for o in old.objects]);self.assertEqual(old,bpy.context.scene)
        with self.assertRaises(ValueError):self.create()
    def test_existing_directory_refused(self):
        with tempfile.TemporaryDirectory() as x:
            with self.assertRaises(ValueError):sh.main(CLI+["--save-blend","--output-dir",x])
            self.assertIsNone(bpy.data.scenes.get(sh.SCENE_NAME))
    def test_actual_rendered_shadow_proxy_changes(self):
        s,foliage,branch,receiver,light,camera=self.create()
        with tempfile.TemporaryDirectory() as x:
            root=Path(x);result=sh.render_demo(s,root)
            vals=list(result.values());self.assertTrue(all(q["darkness_weight"]>30 for q in vals))
            max_shift=max(math.hypot(a["centroid_x"]-b["centroid_x"],a["centroid_y"]-b["centroid_y"]) for a in vals for b in vals)
            self.assertGreater(max_shift,2)
            self.assertGreater(max(q["darkness_weight"] for q in vals)-min(q["darkness_weight"] for q in vals),10)
            self.assertEqual(len(list(root.glob("*.png"))),3)
            self.assertLess(sum(p.stat().st_size for p in root.iterdir()),20*1024*1024)
            print("Actual rendered receiver shadow max centroid shift",max_shift,"pixels; proxy",result)
if __name__=="__main__":
    r=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    if not r.wasSuccessful():raise RuntimeError("shadow tests failed")
