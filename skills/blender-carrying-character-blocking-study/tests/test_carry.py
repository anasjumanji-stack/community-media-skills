import math
from pathlib import Path
import sys,unittest
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from carrying import create_carry_study

def at(s,f,sub=0):
    bpy.context.scene.frame_set(f,subframe=sub);d=bpy.context.evaluated_depsgraph_get()
    def p(o):return tuple(o.evaluated_get(d).matrix_world.translation)
    return p(s["root"]),[p(o) for o in s["hands"]],[p(o) for o in s["contacts"]]
class Tests(unittest.TestCase):
    def test_two_hand_contacts_during_motion(self):
        s=create_carry_study(bpy.context.collection,name="Motion",distance=1.2,cycles=2)
        for f in range(1,81):
            for sub in (0,.5):
                root,hands,contacts=at(s,f,sub)
                for a,b in zip(hands,contacts):self.assertLess(math.dist(a,b),2e-6)
                self.assertAlmostEqual(root[1],-1.2*(f+sub-1)/80,places=5)
        self.assertAlmostEqual(at(s,81)[0][1],-1.2,places=5)
    def test_actual_leg_poses_and_clearance(self):
        s=create_carry_study(bpy.context.collection,name="Legs")
        angles=[]
        for f in range(1,82):
            bpy.context.scene.frame_set(f);d=bpy.context.evaluated_depsgraph_get()
            angles.append(s["legs"][0][0].evaluated_get(d).rotation_euler.x)
            feet=[o.evaluated_get(d) for o in s["feet"]]
            minz=min((o.matrix_world @ v.co).z for o in feet for v in o.data.vertices)
            self.assertGreaterEqual(minz,-1e-5);self.assertAlmostEqual(minz,0,places=5)
        self.assertGreater(max(angles)-min(angles),.50)
    def test_repeatability_and_prop_local(self):
        a=create_carry_study(bpy.context.collection,name="RepA");b=create_carry_study(bpy.context.collection,name="RepB")
        self.assertEqual(at(a,31),at(b,31))
        original=tuple(a["prop"].location)
        for f in (1,21,81):at(a,f);self.assertEqual(tuple(a["prop"].location),original)
    def test_no_mutation(self):
        scene=bpy.context.scene;before=(scene.frame_start,scene.frame_end,scene.camera,scene.render.fps)
        s=create_carry_study(bpy.context.collection,name="Existing");n=len(bpy.data.objects)
        with self.assertRaises(ValueError):create_carry_study(bpy.context.collection,name="Existing")
        self.assertEqual(n,len(bpy.data.objects));self.assertEqual(s["root"],bpy.data.objects["Existing_Root"])
        self.assertEqual(before,(scene.frame_start,scene.frame_end,scene.camera,scene.render.fps))
    def test_invalid(self):
        for args in [{"name":"bad name"},{"scale":0},{"distance":float("nan")},{"cycles":7},
                     {"stride_degrees":29},{"frame_end":15},{"frame_end":37,"cycles":6},{"distance":3,"cycles":1}]:
            with self.assertRaises(ValueError):create_carry_study(bpy.context.collection,**args)
        with self.assertRaises(ValueError):create_carry_study(None)

if __name__=="__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    if not result.wasSuccessful():raise SystemExit(1)
