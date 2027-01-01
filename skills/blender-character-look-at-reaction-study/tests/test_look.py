import math
from pathlib import Path
import sys,unittest
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from look_at import create_look_study

def sample(s,f,target,sub=0):
    bpy.context.scene.frame_set(f,subframe=sub);d=bpy.context.evaluated_depsgraph_get()
    def direction(o):
        e=o.evaluated_get(d);p=e.matrix_world.translation;v=e.matrix_world.to_quaternion()@Vector((0,-1,0))
        return v.dot((Vector(target)-p).normalized()),tuple(v),tuple(e.rotation_euler)
    torso=s["torso"].evaluated_get(d)
    return direction(s["head"]),[direction(o) for o in s["eyes"]],tuple(torso.matrix_world.translation)
class Tests(unittest.TestCase):
    def test_two_held_targets_and_fixed_torso(self):
        s=create_look_study(bpy.context.collection,name="Motion")
        for j,key,marker in ((1,"target_a",s["markers"][0]),(3,"target_b",s["markers"][1])):
            bpy.context.scene.frame_set(s["beats"][j])
            d=bpy.context.evaluated_depsgraph_get();evaluated=marker.evaluated_get(d)
            center=sum((evaluated.matrix_world @ v.co for v in evaluated.data.vertices),Vector((0,0,0)))/len(evaluated.data.vertices)
            self.assertLess((center-Vector(s[key])).length,2e-5)
            for f in range(s["beats"][j],s["beats"][j+1]+1):
                h,e,t=sample(s,f,s[key])
                self.assertGreater(h[0],.99999)
                self.assertTrue(all(v[0]>.9999 for v in e))
                self.assertEqual(t,(0,0,0))
    def test_independent_eye_anticipation(self):
        s=create_look_study(bpy.context.collection,name="Eyes")
        neutral=sample(s,s["beats"][0],s["target_a"])
        f=s["beats"][0]+3;early=sample(s,f,s["target_a"])
        self.assertGreater(math.dist(early[1][0][2],neutral[1][0][2]),.015)
        self.assertGreater(early[1][0][0],early[0][0])
        a=sample(s,s["beats"][1],s["target_a"]);b=sample(s,s["beats"][3],s["target_b"])
        self.assertGreater(math.dist(a[0][1],b[0][1]),.4)
        final=sample(s,s["beats"][-1],s["target_a"])
        self.assertLess(math.dist(final[0][1],neutral[0][1]),1e-6)
    def test_repeatability_and_bounds(self):
        a=create_look_study(bpy.context.collection,name="RepA");b=create_look_study(bpy.context.collection,name="RepB")
        self.assertEqual(sample(a,42,a["target_b"]),sample(b,42,b["target_b"]))
        for f in range(1,97,3):
            _,eyes,_=sample(a,f,a["target_a"])
            for e in eyes:self.assertLessEqual(abs(e[2][0]),math.radians(18)+1e-6);self.assertLessEqual(abs(e[2][2]),math.radians(23)+1e-6)
    def test_no_mutation(self):
        scene=bpy.context.scene;before=(scene.frame_start,scene.frame_end,scene.camera,scene.render.fps)
        s=create_look_study(bpy.context.collection,name="Existing");n=len(bpy.data.objects)
        with self.assertRaises(ValueError):create_look_study(bpy.context.collection,name="Existing")
        self.assertEqual(n,len(bpy.data.objects));self.assertEqual(s["head"],bpy.data.objects["Existing_HeadPivot"])
        self.assertEqual(before,(scene.frame_start,scene.frame_end,scene.camera,scene.render.fps))
    def test_invalid(self):
        for args in [{"name":"bad name"},{"scale":0},{"target_a":(0,0,1)},{"target_a":(1.4,-.8,2.2)},
                     {"target_a":(.9,-2,1.65)},{"target_b":(0,-2,float("nan"))},{"frame_end":20},{"frame_end":1000}]:
            with self.assertRaises(ValueError):create_look_study(bpy.context.collection,**args)
        with self.assertRaises(ValueError):create_look_study(None)
if __name__=="__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    if not result.wasSuccessful():raise SystemExit(1)
