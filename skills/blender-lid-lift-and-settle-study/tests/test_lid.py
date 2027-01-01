import math
from pathlib import Path
import sys,unittest
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from lid import create_lid_study

def sample(s,f,sub=0):
    bpy.context.scene.frame_set(f,subframe=sub);d=bpy.context.evaluated_depsgraph_get()
    lid=s["lid"].evaluated_get(d);knob=s["knob"].evaluated_get(d);p=s["pivot"].evaluated_get(d);pot=s["pot"].evaluated_get(d)
    low=min((o.matrix_world @ v.co).z for o in (lid,knob) for v in o.data.vertices)
    return low-s["rim_z"],p.rotation_euler.y,tuple(pot.matrix_world.translation)
class Tests(unittest.TestCase):
    def test_clearance_and_contact(self):
        s=create_lid_study(bpy.context.collection,name="Motion")
        for f in range(s["beats"][0],s["beats"][-1]):
            for sub in (0,.5):
                clear,a,pot=sample(s,f,sub);self.assertGreaterEqual(clear,-1e-4);self.assertEqual(pot,(0,0,0))
        for i in (0,1,6,7):
            c,a,_=sample(s,s["beats"][i]);self.assertAlmostEqual(c,0,places=5);self.assertAlmostEqual(a,0,places=6)
        for i in (2,3,4,5):self.assertAlmostEqual(sample(s,s["beats"][i])[0],s["lift"],places=5)
    def test_tilt_hold_and_relevel(self):
        s=create_lid_study(bpy.context.collection,name="Pose",tilt_degrees=35)
        a=[sample(s,f)[1] for f in s["beats"]]
        self.assertAlmostEqual(a[2],0,places=6);self.assertAlmostEqual(a[3],math.radians(35),places=6)
        self.assertAlmostEqual(a[3],a[4],places=6);self.assertAlmostEqual(a[5],0,places=6)
    def test_rim_top_and_repeatability(self):
        a=create_lid_study(bpy.context.collection,name="RepA");b=create_lid_study(bpy.context.collection,name="RepB")
        self.assertEqual(sample(a,42),sample(b,42))
        self.assertAlmostEqual(max(v.co.z for v in a["pot"].data.vertices),a["rim_z"],places=6)
    def test_no_mutation(self):
        scene=bpy.context.scene;before=(scene.frame_start,scene.frame_end,scene.camera,scene.render.fps)
        s=create_lid_study(bpy.context.collection,name="Existing");n=len(bpy.data.objects)
        with self.assertRaises(ValueError):create_lid_study(bpy.context.collection,name="Existing")
        self.assertEqual(n,len(bpy.data.objects));self.assertEqual(s["pot"],bpy.data.objects["Existing_Pot"])
        self.assertEqual(before,(scene.frame_start,scene.frame_end,scene.camera,scene.render.fps))
    def test_invalid(self):
        for args in [{"name":"bad name"},{"radius":0},{"pot_height":float("nan")},{"wall":.12,"radius":.2},
                     {"lift":0},{"tilt_degrees":46},{"frame_end":30},{"frame_end":1000}]:
            with self.assertRaises(ValueError):create_lid_study(bpy.context.collection,**args)
        with self.assertRaises(ValueError):create_lid_study(None)
if __name__=="__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    if not result.wasSuccessful():raise SystemExit(1)
