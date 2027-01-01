import math
from pathlib import Path
import sys,unittest
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from spring import create_spring_study

def points(s,f):
    bpy.context.scene.frame_set(f)
    ev=s["spring"].evaluated_get(bpy.context.evaluated_depsgraph_get())
    return [tuple(x.co) for x in ev.data.vertices]
def length(p,n=10):
    a=sum(v[2] for v in p[:n])/n;b=sum(v[2] for v in p[-n:])/n;return b-a
class Tests(unittest.TestCase):
    def test_fixed_base_and_lengths(self):
        s=create_spring_study(bpy.context.collection,name="Motion")
        f=s["pose_frames"];p=[points(s,v) for v in f]
        self.assertEqual(p[0][:10],p[1][:10]);self.assertEqual(p[0][:10],p[3][:10])
        self.assertEqual(p[0],p[-1]);self.assertEqual(p[0],p[2])
        for a,b in zip(p,[s["rest_length"],s["compressed_length"],s["rest_length"],s["stretched_length"],s["rest_length"]]):
            self.assertAlmostEqual(length(a),b,places=5)
    def test_smooth_and_bounds(self):
        s=create_spring_study(bpy.context.collection,name="Smooth",frame_end=81)
        fs=s["pose_frames"];vals=[length(points(s,f)) for f in range(fs[0],fs[-1]+1)]
        self.assertGreaterEqual(min(vals),s["compressed_length"]-1e-6)
        self.assertLessEqual(max(vals),s["stretched_length"]+1e-6)
        delta=[abs(a-b) for a,b in zip(vals,vals[1:])]
        self.assertLess(delta[0],max(delta)*.2)
        self.assertTrue(all(a>=b for a,b in zip(vals[:20],vals[1:21])))
    def test_repeatability(self):
        a=create_spring_study(bpy.context.collection,name="RepA");b=create_spring_study(bpy.context.collection,name="RepB")
        self.assertEqual(points(a,23),points(b,23))
    def test_no_mutation(self):
        scene=bpy.context.scene;state=(scene.frame_start,scene.frame_end,scene.camera,scene.render.fps)
        a=create_spring_study(bpy.context.collection,name="Existing");n=len(bpy.data.objects)
        with self.assertRaises(ValueError):create_spring_study(bpy.context.collection,name="Existing")
        self.assertEqual(n,len(bpy.data.objects));self.assertEqual(a["spring"],bpy.data.objects["Existing"])
        self.assertEqual(state,(scene.frame_start,scene.frame_end,scene.camera,scene.render.fps))
    def test_invalid(self):
        for args in [{"name":"bad name"},{"coil_radius":0},{"wire_radius":.12},{"turns":13},
                     {"rest_length":float("nan")},{"compressed_ratio":.1},{"stretched_ratio":1},
                     {"rest_length":.3,"turns":12},{"frame_end":10}]:
            with self.assertRaises(ValueError):create_spring_study(bpy.context.collection,**args)
        with self.assertRaises(ValueError):create_spring_study(None)
if __name__=="__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    if not result.wasSuccessful():raise SystemExit(1)
