import math,sys,tempfile,unittest
from pathlib import Path
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
import build_ribbon as rb
P=dict(frames=49,segments=12,lag=2,travel=2.6,amplitude=.36,width=.18,authorized=True)
CLI=["--create-blank-test-scene","--frames","49","--segments","12","--lag","2",
     "--travel","2.6","--amplitude",".36","--width",".18"]
class Tests(unittest.TestCase):
    def tearDown(self):
        s=bpy.data.scenes.get(rb.SCENE_NAME)
        if s:
            if bpy.context.window.scene==s:bpy.context.window.scene=next(x for x in bpy.data.scenes if x!=s)
            bpy.data.scenes.remove(s)
    def create(self,**kw):return rb.build(**{**P,**kw})
    def graph(self,s,f):
        bpy.context.window.scene=s;s.frame_set(f);bpy.context.view_layer.update();return bpy.context.evaluated_depsgraph_get()
    def test_actual_all_frames_delayed_center_and_driver(self):
        s,d,r,floor=self.create();max_error=0
        for i in range(49):
            dg=self.graph(s,i+1);driver=d.evaluated_get(dg).matrix_world.translation
            self.assertLess((driver-rb.path(i,49,2.6,.36)).length,2e-5)
            e=r.evaluated_get(dg);vv=[e.matrix_world @ v.co for v in e.data.vertices]
            for j in range(13):
                center=(vv[2*j]+vv[2*j+1])/2
                expected=rb.path(i-j*2,49,2.6,.36)
                error=(center-expected).length;max_error=max(error,max_error)
                self.assertLess(error,2e-5)
                self.assertAlmostEqual((vv[2*j]-vv[2*j+1]).length,.18,places=5)
            self.assertGreater((driver-(vv[-1]+vv[-2])/2).length,.5)
        print("Actual maximum section center lag target error",max_error)
    def test_actual_historical_driver_positions(self):
        s,d,r,floor=self.create();saved={}
        for i in range(49):
            dg=self.graph(s,i+1);saved[i]=d.evaluated_get(dg).matrix_world.translation.copy()
        dg=self.graph(s,41);e=r.evaluated_get(dg);vv=[e.matrix_world @ v.co for v in e.data.vertices]
        for j in range(13):
            self.assertLess(((vv[2*j]+vv[2*j+1])/2-saved[40-2*j]).length,2e-5)
    def test_mesh_shared_edge_topology_and_animation(self):
        s,d,r,floor=self.create()
        self.assertEqual(len(r.data.vertices),26);self.assertEqual(len(r.data.polygons),12)
        for i in range(11):
            a=set(r.data.polygons[i].vertices);b=set(r.data.polygons[i+1].vertices)
            self.assertEqual(len(a&b),2)
        self.assertEqual(len(r.data.shape_keys.key_blocks),49)
        self.assertIsNotNone(r.data.shape_keys.animation_data.action)
        self.assertIsNotNone(d.animation_data.action)
        self.assertEqual(s.render.threads,2)
    def test_invalid_bounds_no_creation(self):
        for kw in ({"frames":23},{"segments":25},{"lag":0},{"travel":.5},
                   {"amplitude":float("nan")},{"width":.3},{"authorized":False}):
            with self.subTest(kw=kw),self.assertRaises(ValueError):self.create(**kw)
            self.assertIsNone(bpy.data.scenes.get(rb.SCENE_NAME))
    def test_startup_unchanged_and_collision(self):
        old=bpy.context.scene;before=[(o.name,tuple(o.location)) for o in old.objects]
        self.create();self.assertEqual(before,[(o.name,tuple(o.location)) for o in old.objects])
        self.assertEqual(old,bpy.context.scene)
        with self.assertRaises(ValueError):self.create()
    def test_existing_folder_refused(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):rb.main(CLI+["--save-blend","--output-dir",d])
            self.assertIsNone(bpy.data.scenes.get(rb.SCENE_NAME))
    def test_actual_fixed_camera_preview(self):
        s,d,r,floor=self.create();rb.demo(s,49,12,2,2.6,.36)
        with tempfile.TemporaryDirectory() as x:
            directory=Path(x);rb.render_demo(s,directory);ims=[];data=[]
            try:
                for label in ("start","midpoint","end"):
                    im=bpy.data.images.load(str(directory/f"{label}.png"),check_existing=False)
                    ims.append(im);self.assertEqual(tuple(im.size),(96,96));data.append(list(im.pixels))
                diff=[sum(abs(x-y) for i,(x,y) in enumerate(zip(a,b)) if i%4!=3)/(96*96*3)
                       for a,b in zip(data,data[1:])]
                self.assertTrue(all(v>.001 for v in diff));self.assertIsNone(s.camera.animation_data)
                self.assertLess(sum(p.stat().st_size for p in directory.iterdir()),20*1024*1024)
                print("Actual fixed-camera RGB differences",diff)
            finally:
                for im in ims:bpy.data.images.remove(im)
if __name__=="__main__":
    r=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    if not r.wasSuccessful():raise RuntimeError("ribbon tests failed")
