import math
from pathlib import Path
import sys,unittest
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from telescope import create_telescope_study

def state(s,f,sub=0):
    bpy.context.scene.frame_set(f,subframe=sub);d=bpy.context.evaluated_depsgraph_get()
    return [tuple(s[k].evaluated_get(d).matrix_world.translation) for k in ("root","middle_pivot","inner_pivot","end_effector")]
class Tests(unittest.TestCase):
    def test_overlap_root_and_reach(self):
        s=create_telescope_study(bpy.context.collection,name="Motion",reach_fraction=1,frame_end=81)
        L,M,I=s["lengths"]
        for f in range(1,81):
            for sub in (0,.5):
                root,mp,ip,tip=state(s,f,sub)
                self.assertEqual(root,(0,0,0))
                mid_start=mp[0];inner_start=ip[0]-mp[0]
                # Compute actual interval intersection lengths, not only distance to parent end.
                a=min(L,mid_start+M)-max(0,mid_start);b=min(M,inner_start+I)-max(0,inner_start)
                self.assertGreaterEqual(a,s["min_overlap"]-1e-6);self.assertGreaterEqual(b,s["min_overlap"]-1e-6)
                self.assertAlmostEqual(tip[0]-ip[0],I,places=6)
        self.assertAlmostEqual(state(s,s["extend_frame"])[-1][0],s["target_reach"],places=6)
        self.assertAlmostEqual(state(s,81)[-1][0],s["rest_reach"],places=6)
    def test_easing_and_hold(self):
        s=create_telescope_study(bpy.context.collection,name="Ease",frame_end=81)
        p=[state(s,f)[-1][0] for f in range(1,s["extend_frame"]+1)]
        speed=[b-a for a,b in zip(p,p[1:])]
        self.assertGreater(max(speed),.01);self.assertLess(speed[0],max(speed)*.2)
        self.assertLess(speed[-1],max(speed)*.2)
        self.assertAlmostEqual(state(s,s["extend_frame"])[-1][0],state(s,s["return_frame"])[-1][0],places=6)
    def test_hollow_geometry(self):
        s=create_telescope_study(bpy.context.collection,name="Geometry")
        self.assertEqual(len(s["outer"].data.vertices),16);self.assertEqual(len(s["middle"].data.vertices),16)
        self.assertEqual(len(s["inner"].data.vertices),8)
        self.assertGreater(s["target_reach"],s["rest_reach"])
    def test_no_mutation(self):
        scene=bpy.context.scene;before=(scene.frame_start,scene.frame_end,scene.render.fps,scene.camera)
        s=create_telescope_study(bpy.context.collection,name="Existing");n=len(bpy.data.objects)
        with self.assertRaises(ValueError):create_telescope_study(bpy.context.collection,name="Existing")
        self.assertEqual(n,len(bpy.data.objects));self.assertEqual(s["root"],bpy.data.objects["Existing_Root"])
        self.assertEqual(before,(scene.frame_start,scene.frame_end,scene.render.fps,scene.camera))
    def test_invalid(self):
        for args in [{"name":"bad name"},{"base_length":0},{"width":float("nan")},{"min_overlap":.46},
                     {"width":1,"base_length":.5},{"reach_fraction":0},{"frame_end":13},{"hold_fraction":.6}]:
            with self.assertRaises(ValueError):create_telescope_study(bpy.context.collection,**args)
        with self.assertRaises(ValueError):create_telescope_study(None)
if __name__=="__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    if not result.wasSuccessful():raise SystemExit(1)
