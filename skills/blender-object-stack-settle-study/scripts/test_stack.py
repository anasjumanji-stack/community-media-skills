import math,sys,tempfile,unittest
from pathlib import Path
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
import build_stack as st
P=dict(count=4,box_height=.36,lift=.50,frames_per_box=12,rebound_fraction=.15,authorized=True)
CLI=["--create-blank-test-scene","--count","4","--box-height",".36","--lift",".50",
     "--frames-per-box","12","--rebound-fraction",".15"]

class Tests(unittest.TestCase):
    def tearDown(self):
        s=bpy.data.scenes.get(st.SCENE_NAME)
        if s:
            if bpy.context.window.scene==s:bpy.context.window.scene=next(x for x in bpy.data.scenes if x!=s)
            bpy.data.scenes.remove(s)
    def create(self,**kw):return st.build(**{**P,**kw})
    def graph(self,s,f):
        bpy.context.window.scene=s;s.frame_set(f);bpy.context.view_layer.update()
        return bpy.context.evaluated_depsgraph_get()
    def bounds(self,o,dg):
        e=o.evaluated_get(dg);mesh=e.to_mesh()
        try:
            z=[(e.matrix_world @ v.co).z for v in mesh.vertices];return min(z),max(z)
        finally:e.to_mesh_clear()
    def test_actual_every_frame_floor_and_spacing(self):
        s,boxes,floor=self.create();min_gap=1e10
        for f in range(1,s.frame_end+1):
            dg=self.graph(s,f);bb=[self.bounds(o,dg) for o in boxes]
            self.assertGreaterEqual(bb[0][0],-1e-6)
            for a,b in zip(bb,bb[1:]):
                gap=b[0]-a[1];min_gap=min(gap,min_gap);self.assertGreaterEqual(gap,-1e-5)
        self.assertAlmostEqual(bb[0][0],0,places=5)
        self.assertTrue(all(abs(b[0]-a[1])<1e-5 for a,b in zip(bb,bb[1:])))
        print("Minimum evaluated adjacent gap",min_gap)
    def test_independent_keyframes_and_measured_rest(self):
        s,boxes,floor=self.create()
        self.assertEqual(len({o.animation_data.action.as_pointer() for o in boxes}),4)
        expected=st.centers(48,4,.36,.5,12,.15)
        dg=self.graph(s,49)
        for o,z in zip(boxes,expected):self.assertAlmostEqual(o.evaluated_get(dg).matrix_world.translation.z,z,places=5)
        self.assertEqual(s.frame_end,49);self.assertEqual(s.render.threads,2)
    def test_analytic_bounded_extremes_and_rebound(self):
        for count in (2,8):
            for height in (.14,.60):
                for lift in (.08,.70):
                    for f in range(count*40+1):
                        zs=st.centers(f,count,height,lift,40,.25)
                        self.assertGreaterEqual(zs[0]-height/2,-1e-8)
                        self.assertTrue(all(b-a>=height-1e-8 for a,b in zip(zs,zs[1:])))
        # first box actually touches then rebounds then rests.
        zs=[st.centers(f,4,.36,.5,40,.15)[0] for f in (0,24,32,40)]
        self.assertAlmostEqual(zs[1],.18,places=5);self.assertGreater(zs[2],zs[1])
        self.assertAlmostEqual(zs[3],.18,places=5)
    def test_invalid_parameters_no_scene(self):
        for kw in ({"count":True},{"count":9},{"box_height":.1},{"lift":0},{"frames_per_box":7},
                   {"rebound_fraction":.4},{"authorized":False}):
            with self.subTest(kw=kw),self.assertRaises(ValueError):self.create(**kw)
            self.assertIsNone(bpy.data.scenes.get(st.SCENE_NAME))
    def test_startup_scene_and_collision(self):
        old=bpy.context.scene;before=[(o.name,tuple(o.location)) for o in old.objects]
        self.create();self.assertEqual(before,[(o.name,tuple(o.location)) for o in old.objects])
        self.assertEqual(old,bpy.context.scene)
        with self.assertRaises(ValueError):self.create()
    def test_existing_output_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):st.main(CLI+["--save-blend","--output-dir",d])
            self.assertIsNone(bpy.data.scenes.get(st.SCENE_NAME))
    def test_actual_fixed_camera_preview(self):
        s,boxes,floor=self.create();st.demo(s,4,.36,.5)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);st.render_demo(s,root);images=[];pixels=[]
            try:
                for label in ("raised","partial","settled"):
                    im=bpy.data.images.load(str(root/f"{label}.png"),check_existing=False)
                    images.append(im);self.assertEqual(tuple(im.size),(96,96));pixels.append(list(im.pixels))
                diff=[sum(abs(x-y) for i,(x,y) in enumerate(zip(a,b)) if i%4!=3)/(96*96*3)
                      for a,b in zip(pixels,pixels[1:])]
                self.assertTrue(all(v>.001 for v in diff));self.assertIsNone(s.camera.animation_data)
                self.assertLess(sum(p.stat().st_size for p in root.iterdir()),20*1024*1024)
                print("Actual raised/partial/settled RGB differences",diff)
            finally:
                for im in images:bpy.data.images.remove(im)
if __name__=="__main__":
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    if not result.wasSuccessful():raise RuntimeError("settle tests failed")
