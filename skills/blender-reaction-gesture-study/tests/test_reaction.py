import math
from pathlib import Path
import sys,unittest
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from reaction import create_reaction_study

def sample(s,f,sub=0):
    bpy.context.scene.frame_set(f,subframe=sub);d=bpy.context.evaluated_depsgraph_get()
    hand=s["hand"].evaluated_get(d);torso=s["torso"].evaluated_get(d);root=s["root"].evaluated_get(d)
    p=hand.matrix_world.translation;direction=hand.matrix_world.to_quaternion()@Vector((1,0,0))
    target=Vector(s["target"])
    return direction.dot((target-p).normalized()),tuple(p),torso.rotation_euler.y,tuple(root.matrix_world.translation)
class Tests(unittest.TestCase):
    def test_evaluated_target_aim_and_root(self):
        for i,target in enumerate(((1.4,.8),(2.5,2.2))):
            s=create_reaction_study(bpy.context.collection,name=f"Motion{i}",target=target)
            for f in range(s["beats"][2],s["beats"][3]+1):
                aim,p,lean,root=sample(s,f)
                self.assertGreater(aim,.99999);self.assertEqual(root,(0,0,0))
                self.assertGreater(math.dist(p,s["target"]),.1)
    def test_anticipation_settle_and_motion(self):
        s=create_reaction_study(bpy.context.collection,name="Beats");v=[sample(s,f) for f in s["beats"]]
        self.assertLess(v[1][2],-.10);self.assertGreater(v[2][2],.10)
        self.assertLess(abs(v[-1][2]),1e-6);self.assertGreater(math.dist(v[0][1],v[2][1]),.2)
        self.assertLess(math.dist(v[0][1],v[-1][1]),1e-6)
    def test_repeatability(self):
        a=create_reaction_study(bpy.context.collection,name="RepA");b=create_reaction_study(bpy.context.collection,name="RepB")
        self.assertEqual(sample(a,42),sample(b,42))
    def test_no_mutation(self):
        scene=bpy.context.scene;before=(scene.frame_start,scene.frame_end,scene.camera,scene.render.fps)
        s=create_reaction_study(bpy.context.collection,name="Existing");n=len(bpy.data.objects)
        with self.assertRaises(ValueError):create_reaction_study(bpy.context.collection,name="Existing")
        self.assertEqual(n,len(bpy.data.objects));self.assertEqual(s["root"],bpy.data.objects["Existing_Root"])
        self.assertEqual(before,(scene.frame_start,scene.frame_end,scene.camera,scene.render.fps))
    def test_invalid(self):
        for args in [{"name":"bad name"},{"scale":0},{"target":(0,1)},{"target":(2,float("nan"))},{"target":(1,2,3)},{"frame_end":20},{"frame_end":1000}]:
            with self.assertRaises(ValueError):create_reaction_study(bpy.context.collection,**args)
        with self.assertRaises(ValueError):create_reaction_study(None)
if __name__=="__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    if not result.wasSuccessful():raise SystemExit(1)
