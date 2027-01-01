import sys,tempfile,unittest
from pathlib import Path
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
import build_slide as d
P=dict(frames=49,length=2.1,width=.72,slope=.45,bead_radius=.11,authorized=True)
CLI=["--create-blank-test-scene","--frames","49","--length","2.1","--width",".72","--slope",".45","--bead-radius",".11"]
class Tests(unittest.TestCase):
    def tearDown(self):
        s=bpy.data.scenes.get(d.SCENE_NAME)
        if s:
            if bpy.context.window.scene==s:bpy.context.window.scene=next(x for x in bpy.data.scenes if x!=s)
            bpy.data.scenes.remove(s)
    def create(self,**kw):return d.build(**{**P,**kw})
    def graph(self,s,f):
        bpy.context.window.scene=s;s.frame_set(f);bpy.context.view_layer.update()
        return bpy.context.evaluated_depsgraph_get()
    def test_actual_bead_normal_contact_and_tangent_every_frame(self):
        s,leaf,bead,guide=self.create();err=0;start=end=None
        for f in range(1,50):
            p,t,n=d.curve(d.progress(f,49),2.1,.45);dg=self.graph(s,f)
            b=bead.evaluated_get(dg).matrix_world.translation;g=guide.evaluated_get(dg).matrix_world
            err=max(err,(b-.11*n-g.translation).length)
            self.assertLess((g.translation-p).length,1e-5);self.assertLess((b-.11*n-p).length,1e-5)
            self.assertGreater((g.to_quaternion() @ Vector((1,0,0))).dot(t),.999999)
            self.assertAlmostEqual((b-g.translation).length,.11,places=5)
            if f==1:start=b.copy()
            if f==49:end=b.copy()
        self.assertGreater(end.x-start.x,1.3);self.assertLess(end.z,start.z)
        print("Actual maximum local contact proxy error",err)
    def test_mesh_centerline_samples_match_curve(self):
        s,leaf,bead,guide=self.create()
        for i in range(d.SECTIONS+1):
            p,t,n=d.curve(i/d.SECTIONS,2.1,.45)
            self.assertLess((leaf.data.vertices[3*i+1].co-p).length,1e-5)
            self.assertAlmostEqual(t.dot(n),0,places=6)
        self.assertEqual(len(leaf.data.polygons),2*d.SECTIONS)
    def test_fixed_leaf_independent_animation(self):
        s,leaf,bead,guide=self.create()
        self.assertIsNone(leaf.animation_data);self.assertNotEqual(bead.animation_data.action,guide.animation_data.action)
        self.assertEqual(s.render.threads,2);self.assertIsNone(s.world)
    def test_invalid_bounds_no_creation(self):
        for kw in ({"frames":23},{"length":1},{"width":1.1},{"slope":float("nan")},{"bead_radius":.17},{"authorized":False}):
            with self.subTest(kw=kw),self.assertRaises(ValueError):self.create(**kw)
            self.assertIsNone(bpy.data.scenes.get(d.SCENE_NAME))
    def test_startup_scene_unchanged_and_collision(self):
        old=bpy.context.scene;before=[(o.name,tuple(o.location)) for o in old.objects]
        self.create();self.assertEqual(before,[(o.name,tuple(o.location)) for o in old.objects]);self.assertEqual(old,bpy.context.scene)
        with self.assertRaises(ValueError):self.create()
    def test_existing_directory_refused(self):
        with tempfile.TemporaryDirectory() as x:
            with self.assertRaises(ValueError):d.main(CLI+["--save-blend","--output-dir",x])
            self.assertIsNone(bpy.data.scenes.get(d.SCENE_NAME))
    def test_actual_fixed_camera_render(self):
        s,leaf,bead,guide=self.create();d.demo(s,2.1,.45)
        with tempfile.TemporaryDirectory() as x:
            root=Path(x);d.render_demo(s,root);ims=[];data=[]
            try:
                for label in ("start","middle","end"):
                    im=bpy.data.images.load(str(root/f"{label}.png"),check_existing=False);ims.append(im)
                    self.assertEqual(tuple(im.size),(96,96));data.append(list(im.pixels))
                diffs=[sum(abs(x-y) for i,(x,y) in enumerate(zip(a,b)) if i%4!=3)/(96*96*3) for a,b in zip(data,data[1:])]
                self.assertTrue(all(v>.001 for v in diffs));self.assertIsNone(s.camera.animation_data)
                self.assertLess(sum(p.stat().st_size for p in root.iterdir()),20*1024*1024)
                print("Actual fixed-camera RGB differences",diffs)
            finally:
                for im in ims:bpy.data.images.remove(im)
if __name__=="__main__":
    r=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    if not r.wasSuccessful():raise RuntimeError("slide tests failed")
