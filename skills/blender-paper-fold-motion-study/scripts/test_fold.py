import sys,tempfile,unittest,math
from pathlib import Path
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
import build_fold as p
P=dict(frames=49,panel_width=.55,sheet_height=.9,left_angle=70,right_angle=85,authorized=True)
CLI=["--create-blank-test-scene","--frames","49","--panel-width",".55","--sheet-height",".9","--left-angle","70","--right-angle","85"]
class Tests(unittest.TestCase):
    def tearDown(self):
        s=bpy.data.scenes.get(p.SCENE_NAME)
        if s:
            if bpy.context.window.scene==s:bpy.context.window.scene=next(x for x in bpy.data.scenes if x!=s)
            bpy.data.scenes.remove(s)
    def create(self,**kw):return p.build(**{**P,**kw})
    def vv(self,s,o,f):
        bpy.context.window.scene=s;s.frame_set(f);bpy.context.view_layer.update()
        e=o.evaluated_get(bpy.context.evaluated_depsgraph_get())
        return [e.matrix_world @ v.co for v in e.data.vertices]
    def test_actual_fixed_seams_panel_lengths_every_frame(self):
        s,paper,floor=self.create();base=self.vv(s,paper,1);err=0
        for f in range(1,50):
            vv=self.vv(s,paper,f)
            expected=p.vertices((f-1)/48,.55,.9,70,85)
            for i,v in enumerate(vv):
                err=max(err,(v-Vector(expected[i])).length)
                self.assertLess((v-Vector(expected[i])).length,1e-5)
            for i in range(2,6):self.assertLess((vv[i]-base[i]).length,1e-6)
            for i in range(6): 
                if i%2==0:self.assertAlmostEqual((vv[i+2]-vv[i]).length,.55,places=5)
            for i in range(0,8,2):self.assertAlmostEqual((vv[i+1]-vv[i]).length,.9,places=5)
        print("Maximum evaluated sheet pose error",err)
    def test_sequence_left_then_right_and_final_angles(self):
        s,paper,floor=self.create()
        a=self.vv(s,paper,1);b=self.vv(s,paper,21);c=self.vv(s,paper,49)
        self.assertGreater(b[0].z,a[0].z+.3);self.assertAlmostEqual(b[6].z,a[6].z,places=5)
        self.assertAlmostEqual(c[0].z-.04,.55*math.sin(math.radians(70)),places=5)
        self.assertAlmostEqual(c[6].z-.04,.55*math.sin(math.radians(85)),places=5)
    def test_single_shared_mesh_and_keyframes(self):
        s,paper,floor=self.create();self.assertEqual(len(paper.data.vertices),8)
        self.assertEqual(len(paper.data.polygons),3)
        for a,b in zip(paper.data.polygons,paper.data.polygons[1:]):self.assertEqual(len(set(a.vertices)&set(b.vertices)),2)
        self.assertEqual(len(paper.data.shape_keys.key_blocks),49);self.assertEqual(s.render.threads,2)
    def test_invalid_bounds_no_creation(self):
        for kw in ({"frames":23},{"frames":121},{"panel_width":.24},{"sheet_height":1.51},
                   {"left_angle":float("nan")},{"right_angle":91},{"authorized":False}):
            with self.subTest(kw=kw),self.assertRaises(ValueError):self.create(**kw)
            self.assertIsNone(bpy.data.scenes.get(p.SCENE_NAME))
    def test_startup_unchanged_and_collision(self):
        old=bpy.context.scene;before=[(o.name,tuple(o.location)) for o in old.objects]
        self.create();self.assertEqual(before,[(o.name,tuple(o.location)) for o in old.objects]);self.assertEqual(old,bpy.context.scene)
        with self.assertRaises(ValueError):self.create()
    def test_existing_output_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):p.main(CLI+["--save-blend","--output-dir",d])
            self.assertIsNone(bpy.data.scenes.get(p.SCENE_NAME))
    def test_real_fixed_camera_previews(self):
        s,paper,floor=self.create();p.demo(s,.55,.9)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p.render_demo(s,root);ims=[];values=[]
            try:
                for label in ("flat","left_folded","both_folded"):
                    im=bpy.data.images.load(str(root/f"{label}.png"),check_existing=False);ims.append(im)
                    self.assertEqual(tuple(im.size),(96,96));values.append(list(im.pixels))
                diffs=[sum(abs(x-y) for i,(x,y) in enumerate(zip(a,b)) if i%4!=3)/(96*96*3)
                       for a,b in zip(values,values[1:])]
                self.assertTrue(all(v>.001 for v in diffs));self.assertIsNone(s.camera.animation_data)
                self.assertLess(sum(x.stat().st_size for x in root.iterdir()),20*1024*1024)
                print("Actual flat/fold/fold RGB differences",diffs)
            finally:
                for im in ims:bpy.data.images.remove(im)
if __name__=="__main__":
    r=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    if not r.wasSuccessful():raise RuntimeError("fold tests failed")
