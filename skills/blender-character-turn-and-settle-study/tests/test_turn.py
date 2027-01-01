import math
from pathlib import Path
import sys,unittest
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from turn_settle import create_turn_study

def sample(s,f):
    bpy.context.scene.frame_set(f);d=bpy.context.evaluated_depsgraph_get()
    def o(k):return s[k].evaluated_get(d)
    def yaw(obj):
        v=obj.matrix_world.to_quaternion()@Vector((0,-1,0));return math.atan2(v.x,-v.y)
    return yaw(o("torso")),yaw(o("head")),tuple(o("pelvis").matrix_world.translation),           [tuple(x.evaluated_get(d).matrix_world.translation) for x in s["feet"]],           [x.evaluated_get(d).rotation_euler.x for x in s["arms"]]
class Tests(unittest.TestCase):
    def test_head_lead_overshoot_and_settle(self):
        for i,deg in enumerate((40,-45)):
            s=create_turn_study(bpy.context.collection,name=f"Motion{i}",turn_degrees=deg)
            v=[sample(s,f) for f in s["beats"]];direction=1 if deg>0 else -1
            self.assertGreater(direction*v[1][1],.15)
            self.assertLess(direction*v[1][0],0)
            self.assertGreater(direction*v[2][1],direction*v[2][0])
            self.assertGreater(direction*v[3][0],direction*s["target_yaw"])
            self.assertAlmostEqual(v[-1][0],s["target_yaw"],places=5)
            self.assertAlmostEqual(v[-1][1],s["target_yaw"],places=5)
    def test_planted_base_and_independent_limb_lag(self):
        s=create_turn_study(bpy.context.collection,name="Base")
        a=sample(s,1);b=sample(s,s["beats"][2]);z=sample(s,s["beats"][-1])
        self.assertGreater(abs(b[4][0]),.15);self.assertAlmostEqual(b[4][0],-b[4][1],places=6)
        self.assertEqual(a[4],z[4])
        for f in range(1,82):
            x=sample(s,f);self.assertEqual(x[2],a[2]);self.assertEqual(x[3],a[3])
            d=bpy.context.evaluated_depsgraph_get()
            for foot in s["feet"]:
                obj=foot.evaluated_get(d);self.assertAlmostEqual(min((obj.matrix_world @ v.co).z for v in obj.data.vertices),0,places=6)
    def test_repeatability(self):
        a=create_turn_study(bpy.context.collection,name="RepA");b=create_turn_study(bpy.context.collection,name="RepB")
        self.assertEqual(sample(a,42),sample(b,42))
    def test_no_mutation(self):
        scene=bpy.context.scene;before=(scene.frame_start,scene.frame_end,scene.camera,scene.render.fps)
        s=create_turn_study(bpy.context.collection,name="Existing");n=len(bpy.data.objects)
        with self.assertRaises(ValueError):create_turn_study(bpy.context.collection,name="Existing")
        self.assertEqual(n,len(bpy.data.objects));self.assertEqual(s["root"],bpy.data.objects["Existing_Root"])
        self.assertEqual(before,(scene.frame_start,scene.frame_end,scene.camera,scene.render.fps))
    def test_invalid(self):
        for args in [{"name":"bad name"},{"scale":0},{"turn_degrees":0},{"turn_degrees":61},{"turn_degrees":float("nan")},{"frame_end":20},{"frame_end":1000}]:
            with self.assertRaises(ValueError):create_turn_study(bpy.context.collection,**args)
        with self.assertRaises(ValueError):create_turn_study(None)
if __name__=="__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    if not result.wasSuccessful():raise SystemExit(1)
