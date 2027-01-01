import math
from pathlib import Path
import sys,unittest
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from hand_curl import create_hand_curl

def sample(s,f):
    bpy.context.scene.frame_set(f);d=bpy.context.evaluated_depsgraph_get()
    def p(o):return tuple(o.evaluated_get(d).matrix_world.translation)
    return p(s["palm"]),[p(o) for o in s["tips"]],[p(o) for o in s["markers"]],[[p(o) for o in g] for g in s["joints"]]
class Tests(unittest.TestCase):
    def test_fixed_palm_tip_proxy_and_links(self):
        s=create_hand_curl(bpy.context.collection,name="Motion")
        start=sample(s,1);hold=sample(s,s["hold"]);end=sample(s,81)
        self.assertEqual(start[0],hold[0]);self.assertEqual(start[0],end[0])
        for i in range(4):
            self.assertGreater(math.dist(start[1][i],start[2][i]),.1)
            self.assertLess(math.dist(hold[1][i],hold[2][i]),2e-6)
            self.assertLess(math.dist(start[1][i],end[1][i]),2e-6)
            chain=[*hold[3][i],hold[1][i]]
            for a,b,L in zip(chain,chain[1:],s["lengths"][i]):self.assertAlmostEqual(math.dist(a,b),L,places=6)
    def test_independent_stagger(self):
        s=create_hand_curl(bpy.context.collection,name="Stagger",stagger_frames=3)
        f=12;bpy.context.scene.frame_set(f);d=bpy.context.evaluated_depsgraph_get()
        a=s["joints"][0][0].evaluated_get(d).rotation_euler.x
        z=s["joints"][3][0].evaluated_get(d).rotation_euler.x
        self.assertGreater(a,z+.001)
    def test_repeatability(self):
        a=create_hand_curl(bpy.context.collection,name="RepA");b=create_hand_curl(bpy.context.collection,name="RepB")
        self.assertEqual(sample(a,26),sample(b,26))
    def test_no_mutation(self):
        scene=bpy.context.scene;before=(scene.frame_start,scene.frame_end,scene.camera,scene.render.fps)
        s=create_hand_curl(bpy.context.collection,name="Existing");n=len(bpy.data.objects)
        with self.assertRaises(ValueError):create_hand_curl(bpy.context.collection,name="Existing")
        self.assertEqual(n,len(bpy.data.objects));self.assertEqual(s["palm"],bpy.data.objects["Existing_Palm"])
        self.assertEqual(before,(scene.frame_start,scene.frame_end,scene.camera,scene.render.fps))
    def test_invalid(self):
        for args in [{"name":"bad name"},{"scale":0},{"curl_strength":float("nan")},{"stagger_frames":5},
                     {"frame_end":20},{"frame_end":37,"stagger_frames":4},{"frame_end":1000}]:
            with self.assertRaises(ValueError):create_hand_curl(bpy.context.collection,**args)
        with self.assertRaises(ValueError):create_hand_curl(None)
if __name__=="__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    if not result.wasSuccessful():raise SystemExit(1)
