import sys,tempfile,unittest,math
from pathlib import Path
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
import build_rise as w
P=dict(frames=49,height=1.6,width=.9,markers=5,start_fraction=.12,end_fraction=.88,authorized=True)
CLI=["--create-blank-test-scene","--frames","49","--height","1.6","--width",".9","--markers","5","--start-fraction",".12","--end-fraction",".88"]
class Tests(unittest.TestCase):
    def tearDown(self):
        s=bpy.data.scenes.get(w.SCENE_NAME)
        if s:
            if bpy.context.window.scene==s:bpy.context.window.scene=next(x for x in bpy.data.scenes if x!=s)
            bpy.data.scenes.remove(s)
    def create(self,**kw):return w.build(**{**P,**kw})
    def graph(self,s,f):
        bpy.context.window.scene=s;s.frame_set(f);bpy.context.view_layer.update();return bpy.context.evaluated_depsgraph_get()
    def coords(self,o,dg):
        e=o.evaluated_get(dg);return [e.matrix_world @ v.co for v in e.data.vertices]
    def test_actual_horizontal_surface_fill_bounds_every_frame(self):
        s,fill,plane,ticks,cross=self.create();values=w.levels(49,1.6,.12,.88);err=0
        for f,z in enumerate(values,1):
            dg=self.graph(s,f);pp=self.coords(plane,dg);bb=self.coords(fill,dg)
            for v in pp:err=max(err,abs(v.z-z));self.assertAlmostEqual(v.z,z,places=5)
            self.assertAlmostEqual(min(v.z for v in bb),0,places=5)
            self.assertAlmostEqual(max(v.z for v in bb),z,places=5)
            self.assertGreaterEqual(z,0);self.assertLessEqual(z,1.6)
        self.assertTrue(all(b>=a for a,b in zip(values,values[1:])))
        print("Actual waterline absolute error",err)
    def test_actual_marker_crossings_and_fixed_ticks(self):
        s,fill,plane,ticks,cross=self.create();actual={}
        for f in range(1,50):
            dg=self.graph(s,f);z=self.coords(plane,dg)[0].z
            for i,tick in enumerate(ticks,1):
                marker=tick.evaluated_get(dg).matrix_world.translation.z
                self.assertAlmostEqual(marker,i*1.6/6,places=5)
                if z>=marker-w.CROSSING_TOLERANCE and str(i) not in actual:actual[str(i)]=f
        self.assertEqual(actual,cross);self.assertEqual(len(cross),5)
        print("Actual waterline marker crossing frames",actual)
    def test_boundary_markers_already_touching_not_new_crossing(self):
        s,fill,plane,ticks,cross=self.create(markers=3,start_fraction=.25,end_fraction=.75)
        self.assertNotIn("1",cross)
        self.assertIn("2",cross)
        self.assertEqual(cross["3"],49)
    def test_independent_animation_and_limits(self):
        s,fill,plane,ticks,cross=self.create()
        self.assertNotEqual(fill.animation_data.action,plane.animation_data.action)
        self.assertTrue(all(t.animation_data is None for t in ticks))
        self.assertEqual(s.render.threads,2);self.assertEqual(s.frame_end,49);self.assertIsNone(s.world)
    def test_invalid_bounds_no_creation(self):
        for kw in ({"frames":23},{"height":.7},{"width":1.4},{"markers":9},
                   {"start_fraction":.4},{"end_fraction":float("nan")},{"authorized":False}):
            with self.subTest(kw=kw),self.assertRaises(ValueError):self.create(**kw)
            self.assertIsNone(bpy.data.scenes.get(w.SCENE_NAME))
    def test_startup_unchanged_and_collision(self):
        old=bpy.context.scene;before=[(o.name,tuple(o.location)) for o in old.objects]
        self.create();self.assertEqual(before,[(o.name,tuple(o.location)) for o in old.objects]);self.assertEqual(old,bpy.context.scene)
        with self.assertRaises(ValueError):self.create()
    def test_existing_output_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):w.main(CLI+["--save-blend","--output-dir",d])
            self.assertIsNone(bpy.data.scenes.get(w.SCENE_NAME))
    def test_actual_fixed_camera_previews(self):
        s,fill,plane,ticks,cross=self.create();w.demo(s,1.6,.9)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);w.render_demo(s,root);ims=[];values=[]
            try:
                for label in ("initial","middle","final"):
                    im=bpy.data.images.load(str(root/f"{label}.png"),check_existing=False);ims.append(im)
                    self.assertEqual(tuple(im.size),(96,96));values.append(list(im.pixels))
                diffs=[sum(abs(x-y) for i,(x,y) in enumerate(zip(a,b)) if i%4!=3)/(96*96*3)
                       for a,b in zip(values,values[1:])]
                self.assertTrue(all(v>.001 for v in diffs));self.assertIsNone(s.camera.animation_data)
                self.assertLess(sum(x.stat().st_size for x in root.iterdir()),20*1024*1024)
                print("Actual initial/middle/final RGB differences",diffs)
            finally:
                for im in ims:bpy.data.images.remove(im)
if __name__=="__main__":
    r=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    if not r.wasSuccessful():raise RuntimeError("rise tests failed")
