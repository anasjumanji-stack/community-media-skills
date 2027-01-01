import math
from pathlib import Path
import sys
sys.dont_write_bytecode = True
import unittest
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from bounce import create_bounce_study

def state(s,frame,subframe=0):
    bpy.context.scene.frame_set(frame,subframe=subframe)
    ob=s["sphere"].evaluated_get(bpy.context.evaluated_depsgraph_get())
    return ob.location.z,tuple(ob.scale),min((ob.matrix_world @ v.co).z for v in ob.data.vertices)
class Tests(unittest.TestCase):
    def test_contact_and_clearance(self):
        s=create_bounce_study(bpy.context.collection,name="Motion",bounces=3)
        for f in range(s["contacts"][0],s["contacts"][-1]):
            for sub in (0,.5):
                z,scale,bottom=state(s,f,sub);self.assertGreaterEqual(bottom,-1e-5)
                self.assertGreaterEqual(scale[2],.6999);self.assertLessEqual(scale[2],1.2001)
        for f in s["contacts"]:self.assertAlmostEqual(state(s,f)[2],0,places=5)
    def test_decay_and_squash(self):
        s=create_bounce_study(bpy.context.collection,name="Decay",height=1.2,decay=.5,bounces=4)
        peaks=[]
        for a,b in zip(s["contacts"],s["contacts"][1:]):
            peaks.append(max(state(s,f)[2] for f in range(a,b+1)))
        self.assertTrue(all(x>y for x,y in zip(peaks,peaks[1:])))
        self.assertAlmostEqual(state(s,s["contacts"][0])[1][2],.8,places=5)
        self.assertTrue(all(a>=b for a,b in zip(s["intervals"],s["intervals"][1:])))
    def test_no_stretch_or_squash(self):
        s=create_bounce_study(bpy.context.collection,name="Rigid",squash=0,stretch=0,create_plane=False)
        self.assertIsNone(s["plane"])
        self.assertEqual(state(s,12)[1],(1,1,1))
    def test_no_mutation_or_overwrite(self):
        scene=bpy.context.scene;settings=(scene.frame_start,scene.frame_end,scene.render.fps,scene.camera)
        a=create_bounce_study(bpy.context.collection,name="Existing");n=len(bpy.data.objects)
        with self.assertRaises(ValueError):create_bounce_study(bpy.context.collection,name="Existing")
        self.assertEqual(n,len(bpy.data.objects));self.assertEqual(settings,(scene.frame_start,scene.frame_end,scene.render.fps,scene.camera))
        self.assertEqual(a["sphere"],bpy.data.objects["Existing_Sphere"])
    def test_invalid(self):
        for options in [{"name":"bad name"},{"radius":0},{"height":float("nan")},{"bounces":7},
                        {"decay":1},{"stretch":.3},{"squash":.4},{"frame_start":100000},{"create_plane":1}]:
            with self.assertRaises(ValueError):create_bounce_study(bpy.context.collection,**options)
        with self.assertRaises(ValueError):create_bounce_study(None)
if __name__=="__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    if not result.wasSuccessful():raise SystemExit(1)
