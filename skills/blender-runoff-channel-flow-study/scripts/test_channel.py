import sys,tempfile,unittest
from pathlib import Path
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
import build_channel as c
P=dict(frames=49,markers=5,length=2.8,drop=.65,width=.42,amplitude=.40,radius=.055,authorized=True)
CLI=["--create-blank-test-scene","--frames","49","--markers","5","--length","2.8","--drop",".65","--width",".42","--amplitude",".40","--radius",".055"]
class Tests(unittest.TestCase):
    def tearDown(self):
        s=bpy.data.scenes.get(c.SCENE_NAME)
        if s:
            if bpy.context.window.scene==s:bpy.context.window.scene=next(x for x in bpy.data.scenes if x!=s)
            bpy.data.scenes.remove(s)
    def create(self,**kw):return c.build(**{**P,**kw})
    def graph(self,s,f):
        bpy.context.window.scene=s;s.frame_set(f);bpy.context.view_layer.update();return bpy.context.evaluated_depsgraph_get()
    def test_actual_centerline_clearance_and_timing_every_frame(self):
        s,bed,beads,ground=self.create();err=0;cross={};prior=None
        for i in range(49):
            dg=self.graph(s,i+1);positions=[]
            for j,b in enumerate(beads):
                u=c.parameter(i,49,j,5);point=c.center(u,2.8,.65,.40);e=b.evaluated_get(dg)
                expected=point+Vector((0,0,.055+c.CLEARANCE));actual=e.matrix_world.translation
                err=max(err,(actual-expected).length);self.assertLess((actual-expected).length,1e-5)
                lowest=min((e.matrix_world @ v.co).z for v in e.data.vertices)
                self.assertAlmostEqual(lowest-point.z,c.CLEARANCE,places=5)
                if actual.x>=-1e-6 and j not in cross:cross[j]=i+1
                positions.append(actual.copy())
            self.assertTrue(all(b.x>a.x for a,b in zip(positions,positions[1:])))
            self.assertTrue(all((b-a).length>.11 for a,b in zip(positions,positions[1:])))
            if prior is not None:self.assertTrue(all(b.z<a.z for a,b in zip(prior,positions)))
            prior=positions
        self.assertEqual(len(cross),5);self.assertTrue(all(cross[j]>cross[j+1] for j in range(4)))
        print("Actual centerline error",err,"distinct halfway passage frames",cross)
    def test_bed_centerline_samples_and_independent_markers(self):
        s,bed,beads,ground=self.create()
        for i in range(c.SEGMENTS+1):
            self.assertLess((bed.data.vertices[5*i+2].co-c.center(i/c.SEGMENTS,2.8,.65,.4)).length,1e-5)
        self.assertIsNone(bed.animation_data)
        self.assertEqual(len({o.data.as_pointer() for o in beads}),5)
        self.assertEqual(len({o.animation_data.action.as_pointer() for o in beads}),5)
        self.assertEqual(s.render.threads,2)
    def test_bounded_analytic_marker_spacing(self):
        for count in (3,6):
            for length in (2,4):
                for i in range(120):
                    points=[c.center(c.parameter(i,120,j,count),length,.4,.25) for j in range(count)]
                    self.assertTrue(all((b-a).length>.13 for a,b in zip(points,points[1:])))
                    self.assertTrue(all(0<c.parameter(i,120,j,count)<1 for j in range(count)))
    def test_invalid_bounds_no_creation(self):
        for kw in ({"frames":23},{"markers":7},{"length":1.9},{"drop":.2},{"width":.56},{"amplitude":float("nan")},{"radius":.066},{"authorized":False}):
            with self.subTest(kw=kw),self.assertRaises(ValueError):self.create(**kw)
            self.assertIsNone(bpy.data.scenes.get(c.SCENE_NAME))
    def test_startup_and_collision(self):
        old=bpy.context.scene;before=[(o.name,tuple(o.location)) for o in old.objects]
        self.create();self.assertEqual(before,[(o.name,tuple(o.location)) for o in old.objects]);self.assertEqual(old,bpy.context.scene)
        with self.assertRaises(ValueError):self.create()
    def test_existing_folder_refused(self):
        with tempfile.TemporaryDirectory() as x:
            with self.assertRaises(ValueError):c.main(CLI+["--save-blend","--output-dir",x])
            self.assertIsNone(bpy.data.scenes.get(c.SCENE_NAME))
    def test_actual_fixed_camera_render(self):
        s,bed,beads,ground=self.create();c.demo(s,2.8,.65)
        with tempfile.TemporaryDirectory() as x:
            root=Path(x);c.render_demo(s,root);ims=[];data=[]
            try:
                for label in ("start","middle","end"):
                    im=bpy.data.images.load(str(root/f"{label}.png"),check_existing=False);ims.append(im)
                    self.assertEqual(tuple(im.size),(96,96));data.append(list(im.pixels))
                diff=[sum(abs(a-b) for i,(a,b) in enumerate(zip(x,y)) if i%4!=3)/(96*96*3) for x,y in zip(data,data[1:])]
                self.assertTrue(all(v>.001 for v in diff));self.assertIsNone(s.camera.animation_data)
                self.assertLess(sum(p.stat().st_size for p in root.iterdir()),20*1024*1024)
                print("Actual channel marker RGB differences",diff)
            finally:
                for im in ims:bpy.data.images.remove(im)
if __name__=="__main__":
    r=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    if not r.wasSuccessful():raise RuntimeError("channel tests failed")
