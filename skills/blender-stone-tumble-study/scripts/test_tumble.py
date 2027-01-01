import math,sys,tempfile,unittest
from pathlib import Path
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
import build_tumble as st
P=dict(turns=3,frames_per_turn=12,scale=.65,width=.60,authorized=True)
CLI=["--create-blank-test-scene","--turns","3","--frames-per-turn","12","--scale",".65","--width",".60"]
class Tests(unittest.TestCase):
    def tearDown(self):
        s=bpy.data.scenes.get(st.SCENE_NAME)
        if s:
            if bpy.context.window.scene==s:bpy.context.window.scene=next(x for x in bpy.data.scenes if x!=s)
            bpy.data.scenes.remove(s)
    def create(self,**kw):return st.build(**{**P,**kw})
    def graph(self,s,f):
        bpy.context.window.scene=s;s.frame_set(f);bpy.context.view_layer.update();return bpy.context.evaluated_depsgraph_get()
    def test_actual_integer_frame_floor_pivots_and_advance(self):
        s,rock,mark,floor,rows,pivots=self.create();err=0;n=len(st.POLY)
        for f,(a,t,idx,pivot) in enumerate(rows,1):
            dg=self.graph(s,f);o=rock.evaluated_get(dg);vv=[o.matrix_world @ v.co for v in o.data.vertices]
            self.assertAlmostEqual(min(v.z for v in vv),0,places=5)
            for j in (idx,n+idx):
                err=max(err,abs(vv[j].x-pivot[0]),abs(vv[j].z-pivot[1]))
                self.assertAlmostEqual(vv[j].x,pivot[0],places=5);self.assertAlmostEqual(vv[j].z,0,places=5)
            self.assertAlmostEqual(mark.evaluated_get(dg).matrix_world.translation.x,pivot[0],places=5)
        self.assertEqual(len(pivots),3);self.assertTrue(all(b[1][0]>a[1][0] for a,b in zip(pivots,pivots[1:])))
        self.assertGreater(rows[-1][1][0],1)
        print("Actual pivot maximum absolute error",err)
    def test_all_six_turns_analytic_floor_contact(self):
        for scale in (.3,1.2):
            poly,rows,pivots=st.poses(6,32,scale)
            self.assertEqual(len(rows),193)
            self.assertEqual(len(set(i for i,_ in pivots)),6)
            self.assertAlmostEqual(rows[-1][0],2*math.pi,places=6)
            for a,t,idx,pivot in rows:
                self.assertAlmostEqual(min(st.rot(p,a)[1]+t[1] for p in poly),0,places=6)
    def test_geometry_faceted_distinct_from_sphere(self):
        s,rock,mark,floor,rows,pivots=self.create()
        self.assertEqual(len(rock.data.vertices),12);self.assertEqual(len(rock.data.polygons),8)
        self.assertEqual(len(rock.animation_data.action.fcurves),6)
        self.assertEqual(s.render.threads,2);self.assertIsNone(s.world)
    def test_invalid_bounds_no_creation(self):
        for kw in ({"turns":0},{"turns":7},{"frames_per_turn":7},{"width":.19},
                   {"scale":float("inf")},{"authorized":False}):
            with self.subTest(kw=kw),self.assertRaises(ValueError):self.create(**kw)
            self.assertIsNone(bpy.data.scenes.get(st.SCENE_NAME))
    def test_startup_unchanged_and_collision(self):
        old=bpy.context.scene;before=[(o.name,tuple(o.location)) for o in old.objects]
        self.create();self.assertEqual(before,[(o.name,tuple(o.location)) for o in old.objects])
        self.assertEqual(old,bpy.context.scene)
        with self.assertRaises(ValueError):self.create()
    def test_existing_output_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):st.main(CLI+["--save-blend","--output-dir",d])
            self.assertIsNone(bpy.data.scenes.get(st.SCENE_NAME))
    def test_real_fixed_camera_preview(self):
        s,rock,mark,floor,rows,pivots=self.create();st.demo(s,rows,.65)
        with tempfile.TemporaryDirectory() as d:
            r=Path(d);st.render_demo(s,r);ims=[];data=[]
            try:
                for label in ("start","midpoint","end"):
                    im=bpy.data.images.load(str(r/f"{label}.png"),check_existing=False)
                    ims.append(im);self.assertEqual(tuple(im.size),(96,96));data.append(list(im.pixels))
                diff=[sum(abs(x-y) for i,(x,y) in enumerate(zip(a,b)) if i%4!=3)/(96*96*3)
                      for a,b in zip(data,data[1:])]
                self.assertTrue(all(v>.001 for v in diff));self.assertIsNone(s.camera.animation_data)
                self.assertLess(sum(p.stat().st_size for p in r.iterdir()),20*1024*1024)
                print("Actual start/mid/end RGB differences",diff)
            finally:
                for im in ims:bpy.data.images.remove(im)
if __name__=="__main__":
    r=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    if not r.wasSuccessful():raise RuntimeError("tumble tests failed")
