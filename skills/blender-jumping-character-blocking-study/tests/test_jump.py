import math
from pathlib import Path
import sys,unittest
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from jumping import create_jump_study

def state(s,f,sub=0):
    bpy.context.scene.frame_set(f,subframe=sub);d=bpy.context.evaluated_depsgraph_get()
    feet=[o.evaluated_get(d) for o in s["feet"]]
    bottom=min((o.matrix_world @ v.co).z for o in feet for v in o.data.vertices)
    root=s["root"].evaluated_get(d)
    knee=s["legs"][0][1].evaluated_get(d)
    arm=s["arms"][0].evaluated_get(d)
    return bottom,tuple(root.location),knee.rotation_euler.x,arm.rotation_euler.x
class Tests(unittest.TestCase):
    def test_contacts_and_airborne_clearance(self):
        s=create_jump_study(bpy.context.collection,name="Motion",height=.7,frame_end=81)
        for f in range(1,82):
            z,_,_,_=state(s,f)
            self.assertGreaterEqual(z,-1e-5)
            if f<=s["launch"] or f>=s["land"]:self.assertAlmostEqual(z,0,places=5)
            else:self.assertGreater(z,0)
        apex=(s["launch"]+s["land"])//2;self.assertAlmostEqual(state(s,apex)[0],.7,delta=.003)
    def test_pose_changes_and_return(self):
        s=create_jump_study(bpy.context.collection,name="Poses")
        v=[state(s,f) for f in s["beats"]]
        self.assertLess(v[1][1][2],v[0][1][2]);self.assertGreater(v[3][1][2],v[0][1][2])
        self.assertGreater(abs(v[1][2]-v[0][2]),.5);self.assertGreater(abs(v[2][3]-v[0][3]),1.0)
        for a,b in zip(v[0][1],v[-1][1]):self.assertAlmostEqual(a,b,places=6)
        self.assertAlmostEqual(v[0][2],v[-1][2],places=6)
    def test_subframe_clearance(self):
        s=create_jump_study(bpy.context.collection,name="Subframe")
        for f in range(1,81):
            self.assertGreaterEqual(state(s,f,.5)[0],-.001)
    def test_no_mutation(self):
        scene=bpy.context.scene;before=(scene.frame_start,scene.frame_end,scene.camera,scene.render.fps)
        r=create_jump_study(bpy.context.collection,name="Existing");n=len(bpy.data.objects)
        with self.assertRaises(ValueError):create_jump_study(bpy.context.collection,name="Existing")
        self.assertEqual(n,len(bpy.data.objects));self.assertEqual(r["root"],bpy.data.objects["Existing_Root"])
        self.assertEqual(before,(scene.frame_start,scene.frame_end,scene.camera,scene.render.fps))
    def test_invalid(self):
        for args in [{"name":"bad name"},{"scale":0},{"height":float("nan")},{"crouch_degrees":51},{"frame_end":20},{"frame_end":1000}]:
            with self.assertRaises(ValueError):create_jump_study(bpy.context.collection,**args)
        with self.assertRaises(ValueError):create_jump_study(None)
if __name__=="__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    if not result.wasSuccessful():raise SystemExit(1)
