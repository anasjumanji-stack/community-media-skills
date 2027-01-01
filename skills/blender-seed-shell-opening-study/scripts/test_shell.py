import sys,tempfile,unittest,math
from collections import Counter
from pathlib import Path
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
import build_shell as sh
P=dict(frames=49,height=.84,width_ratio=.22,depth_ratio=.16,angle=40,authorized=True)
CLI=["--create-blank-test-scene","--frames","49","--height",".84","--width-ratio",".22","--depth-ratio",".16","--angle","40"]
class Tests(unittest.TestCase):
    def tearDown(self):
        s=bpy.data.scenes.get(sh.SCENE_NAME)
        if s:
            if bpy.context.window.scene==s:bpy.context.window.scene=next(x for x in bpy.data.scenes if x!=s)
            bpy.data.scenes.remove(s)
    def create(self,**kw):return sh.build(**{**P,**kw})
    def graph(self,s,f):
        bpy.context.window.scene=s;s.frame_set(f);bpy.context.view_layer.update()
        return bpy.context.evaluated_depsgraph_get()
    def test_actual_fixed_base_gap_and_floor_every_frame(self):
        s,shells,core,floor,geo=self.create();previous=-1;err=0
        for f in range(1,50):
            dg=self.graph(s,f);ends=[]
            for side,o in shells.items():
                eo=o.evaluated_get(dg);vv=[eo.matrix_world @ v.co for v in eo.data.vertices]
                self.assertLess(vv[0].length,1e-6);self.assertGreaterEqual(min(v.z for v in vv),-1e-6);ends.append(vv[-1])
            gap=(ends[0]-ends[1]).length;expected=2*.84*math.sin(sh.theta(f,49,40))
            err=max(err,abs(gap-expected));self.assertAlmostEqual(gap,expected,places=5)
            self.assertGreaterEqual(gap,previous-1e-6);previous=gap
        self.assertGreater(previous,1)
        print("Actual max upper reveal gap error",err,"final gap",previous)
    def test_closed_solid_mesh_topology(self):
        s,shells,core,floor,geo=self.create()
        for side,(vv,faces,tip) in geo.items():
            edges=Counter()
            for face in faces:
                for a,b in zip(face,face[1:]+face[:1]):edges[tuple(sorted((a,b)))]+=1
            self.assertTrue(all(v==2 for v in edges.values()))
            self.assertEqual(len(shells[side].data.vertices),len(vv))
            self.assertTrue(any(p.material_index==1 for p in shells[side].data.polygons))
    def test_bounded_extreme_geometry_never_below_floor(self):
        for h in (.5,1.1):
            for wr in (.15,.24):
                for dr in (.1,.2):
                    for side in (-1,1):
                        vv,_,_=sh.shell_geometry(side,h,wr,dr)
                        for f in range(1,25):
                            a=side*sh.theta(f,24,45)
                            self.assertGreaterEqual(min(-math.sin(a)*x+math.cos(a)*z for x,y,z in vv),-1e-8)
    def test_independent_hinges_and_core_fixed(self):
        s,shells,core,floor,geo=self.create()
        self.assertNotEqual(shells[-1].animation_data.action,shells[1].animation_data.action)
        self.assertIsNone(core.animation_data);self.assertEqual(s.render.threads,2)
        self.assertIsNone(s.world)
    def test_invalid_bounds_no_creation(self):
        for kw in ({"frames":23},{"height":1.2},{"width_ratio":.3},{"depth_ratio":.21},{"angle":46},{"authorized":False}):
            with self.subTest(kw=kw),self.assertRaises(ValueError):self.create(**kw)
            self.assertIsNone(bpy.data.scenes.get(sh.SCENE_NAME))
    def test_startup_and_collision(self):
        old=bpy.context.scene;before=[(o.name,tuple(o.location)) for o in old.objects]
        self.create();self.assertEqual(before,[(o.name,tuple(o.location)) for o in old.objects]);self.assertEqual(old,bpy.context.scene)
        with self.assertRaises(ValueError):self.create()
    def test_existing_directory_refused(self):
        with tempfile.TemporaryDirectory() as x:
            with self.assertRaises(ValueError):sh.main(CLI+["--save-blend","--output-dir",x])
            self.assertIsNone(bpy.data.scenes.get(sh.SCENE_NAME))
    def test_actual_fixed_camera_render(self):
        s,shells,core,floor,geo=self.create();sh.demo(s,.84)
        with tempfile.TemporaryDirectory() as x:
            root=Path(x);sh.render_demo(s,root);ims=[];data=[]
            try:
                for label in ("closed","opening","revealed"):
                    im=bpy.data.images.load(str(root/f"{label}.png"),check_existing=False);ims.append(im)
                    self.assertEqual(tuple(im.size),(96,96));data.append(list(im.pixels))
                diff=[sum(abs(x-y) for i,(x,y) in enumerate(zip(a,b)) if i%4!=3)/(96*96*3)
                      for a,b in zip(data,data[1:])]
                self.assertTrue(all(v>.001 for v in diff));self.assertIsNone(s.camera.animation_data)
                self.assertLess(sum(p.stat().st_size for p in root.iterdir()),20*1024*1024)
                print("Actual closed/open/reveal RGB differences",diff)
            finally:
                for im in ims:bpy.data.images.remove(im)
if __name__=="__main__":
    r=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    if not r.wasSuccessful():raise RuntimeError("shell tests failed")
