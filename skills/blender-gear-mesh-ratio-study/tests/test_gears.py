import math
from pathlib import Path
import sys,unittest
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from gear_ratio import create_gear_study

def state(s,f,sub=0):
    bpy.context.scene.frame_set(f,subframe=sub);deps=bpy.context.evaluated_depsgraph_get()
    a=s["driver"].evaluated_get(deps);b=s["driven"].evaluated_get(deps)
    return tuple(a.matrix_world.translation),tuple(b.matrix_world.translation),float(a.rotation_euler.z),float(b.rotation_euler.z)

class Tests(unittest.TestCase):
    def test_ratio_centers_and_multiple_turns(self):
        s=create_gear_study(bpy.context.collection,name="Motion",teeth_driver=12,teeth_driven=36,turns=2.5,frame_end=101)
        start=state(s,1)
        for f in (1,13,45,101):
            a,b,x,y=state(s,f)
            self.assertEqual(a,start[0]);self.assertEqual(b,start[1])
            self.assertAlmostEqual(math.dist(a,b),s["center_distance"],places=5)
            self.assertAlmostEqual(x,s["driver_travel"]*(f-1)/100,places=5)
            self.assertAlmostEqual(y-start[3],x*s["ratio"],places=5)
        self.assertGreater(state(s,101)[2],2*math.pi)
    def test_reverse_direction_and_subframe(self):
        s=create_gear_study(bpy.context.collection,name="Reverse",turns=-1,frame_end=81)
        start=state(s,1);a=state(s,41,.5)
        self.assertLess(a[2],0);self.assertGreater(a[3]-start[3],0)
        self.assertAlmostEqual((a[3]-start[3])/a[2],s["ratio"],places=5)
    def test_geometry_and_markers(self):
        s=create_gear_study(bpy.context.collection,name="Geometry",teeth_driver=16,teeth_driven=24)
        for obj,n,pitch in zip((s["driver"],s["driven"]),s["teeth"],s["pitch_radii"]):
            self.assertEqual(len(obj.data.vertices),8*n+2)
            self.assertGreater(max(math.hypot(v.co.x,v.co.y) for v in obj.data.vertices),pitch)
            self.assertEqual({p.material_index for p in obj.data.polygons},{0,1})
    def test_no_mutation(self):
        scene=bpy.context.scene;before=(scene.frame_start,scene.frame_end,scene.camera,scene.render.fps)
        r=create_gear_study(bpy.context.collection,name="Existing");n=len(bpy.data.objects)
        with self.assertRaises(ValueError):create_gear_study(bpy.context.collection,name="Existing")
        self.assertEqual(n,len(bpy.data.objects));self.assertEqual(r["driver"],bpy.data.objects["Existing_Driver"])
        self.assertEqual(before,(scene.frame_start,scene.frame_end,scene.camera,scene.render.fps))
    def test_invalid(self):
        for args in [{"name":"bad name"},{"teeth_driver":7},{"teeth_driven":49},{"tooth_scale":float("nan")},
                     {"thickness":0},{"turns":0},{"turns":4,"teeth_driver":48,"frame_end":30},{"frame_end":1000}]:
            with self.assertRaises(ValueError):create_gear_study(bpy.context.collection,**args)
        with self.assertRaises(ValueError):create_gear_study(None)
if __name__=="__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    if not result.wasSuccessful():raise SystemExit(1)
