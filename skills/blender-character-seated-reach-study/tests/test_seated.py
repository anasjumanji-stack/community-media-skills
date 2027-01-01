import math
from pathlib import Path
import sys,unittest
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from seated_reach import create_seated_reach

def sample(s,f,sub=0):
    bpy.context.scene.frame_set(f,subframe=sub);d=bpy.context.evaluated_depsgraph_get()
    def p(k):return tuple(s[k].evaluated_get(d).matrix_world.translation)
    return p("pelvis"),p("shoulder"),p("elbow"),p("hand"),float(s["torso"].evaluated_get(d).rotation_euler.x)
class Tests(unittest.TestCase):
    def test_exact_evaluated_hand_path_and_links(self):
        s=create_seated_reach(bpy.context.collection,name="Motion")
        for f,row in s["plan"].items():
            pelvis,shoulder,elbow,hand,lean=sample(s,f)
            self.assertEqual(pelvis,tuple(s["pelvis"].location))
            self.assertLess(math.dist(hand,row["target"]),2e-6)
            self.assertAlmostEqual(math.dist(shoulder,elbow),s["lengths"][0],places=6)
            self.assertAlmostEqual(math.dist(elbow,hand),s["lengths"][1],places=6)
    def test_hold_prop_lean_and_return(self):
        s=create_seated_reach(bpy.context.collection,name="Beats")
        a,b,c,d,e,f=[sample(s,k) for k in s["beats"]]
        self.assertGreater(c[4],.25);self.assertGreater(math.dist(a[3],c[3]),.25)
        self.assertLess(math.dist(c[3],tuple(s["marker"].matrix_world.translation)),2e-6)
        self.assertLess(math.dist(c[3],d[3]),2e-6);self.assertLess(math.dist(a[3],f[3]),2e-6)
        self.assertAlmostEqual(f[4],0,places=6)
    def test_reject_unreachable_before_allocating(self):
        n=(len(bpy.data.objects),len(bpy.data.meshes),len(bpy.data.materials))
        with self.assertRaises(ValueError):create_seated_reach(bpy.context.collection,name="Unreachable",target=(1.10,.78))
        self.assertEqual(n,(len(bpy.data.objects),len(bpy.data.meshes),len(bpy.data.materials)))
    def test_repeatability_and_no_mutation(self):
        scene=bpy.context.scene;before=(scene.frame_start,scene.frame_end,scene.camera,scene.render.fps)
        a=create_seated_reach(bpy.context.collection,name="RepA");b=create_seated_reach(bpy.context.collection,name="RepB")
        self.assertEqual(sample(a,42),sample(b,42))
        n=len(bpy.data.objects)
        with self.assertRaises(ValueError):create_seated_reach(bpy.context.collection,name="RepA")
        self.assertEqual(n,len(bpy.data.objects));self.assertEqual(before,(scene.frame_start,scene.frame_end,scene.camera,scene.render.fps))
    def test_invalid(self):
        for args in [{"name":"bad name"},{"scale":0},{"target":(0,.7)},{"target":(.6,float("nan"))},{"target":(.6,)},
                     {"lean_degrees":27},{"frame_end":30},{"frame_end":1000}]:
            with self.assertRaises(ValueError):create_seated_reach(bpy.context.collection,**args)
        with self.assertRaises(ValueError):create_seated_reach(None)
if __name__=="__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    if not result.wasSuccessful():raise SystemExit(1)
