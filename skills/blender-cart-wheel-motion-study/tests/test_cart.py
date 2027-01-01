import math
from pathlib import Path
import sys,unittest
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from cart import create_cart_study

def state(s,f,sub=0):
    bpy.context.scene.frame_set(f,subframe=sub);d=bpy.context.evaluated_depsgraph_get()
    root=s["root"].evaluated_get(d);wheels=[o.evaluated_get(d) for o in s["wheels"]]
    p=tuple(root.matrix_world.translation)
    return p,[(tuple(o.matrix_world.translation),o.rotation_euler.y,min((o.matrix_world @ v.co).z for v in o.data.vertices)) for o in wheels],        [tuple(o.evaluated_get(d).matrix_world.translation) for o in [s["body"],*s["axles"]]]
class Tests(unittest.TestCase):
    def test_rotation_ground_and_rigid_offsets(self):
        s=create_cart_study(bpy.context.collection,name="Motion",wheel_radius=.22,distance=2,frame_end=101)
        a,aw,ab=state(s,1)
        for f in (1,13,45,83,101):
            p,wheels,body=state(s,f);traveled=2*(f-1)/100
            self.assertAlmostEqual(p[0],traveled,places=5)
            for (center,angle,z),original in zip(wheels,aw):
                self.assertAlmostEqual(center[0]-original[0][0],traveled,places=5)
                self.assertAlmostEqual(center[2],s["radius"],places=6)
                self.assertAlmostEqual(angle,traveled/s["radius"],places=5)
                self.assertGreaterEqual(z,-1e-5);self.assertLess(z,.001)
            for q,old in zip(body,ab):
                self.assertAlmostEqual(q[0]-old[0],traveled,places=5)
                self.assertEqual(q[1:],old[1:])
    def test_pair_spacing_and_subframes(self):
        s=create_cart_study(bpy.context.collection,name="Pairs")
        _,w,_=state(s,41,.5)
        self.assertAlmostEqual(abs(w[0][0][1]-w[1][0][1]),s["wheel_spacing"],places=5)
        self.assertAlmostEqual(abs(w[0][0][0]-w[2][0][0]),s["axle_spacing"],places=5)
        self.assertTrue(all(abs(x[1]-w[0][1])<1e-6 for x in w))
    def test_marked_geometry_and_plane_optional(self):
        s=create_cart_study(bpy.context.collection,name="Geometry",create_plane=False)
        self.assertIsNone(s["plane"])
        for w in s["wheels"]:
            self.assertEqual(len(w.data.vertices),130);self.assertEqual({p.material_index for p in w.data.polygons},{0,1})
    def test_no_mutation(self):
        scene=bpy.context.scene;before=(scene.frame_start,scene.frame_end,scene.camera,scene.render.fps)
        s=create_cart_study(bpy.context.collection,name="Existing");n=len(bpy.data.objects)
        with self.assertRaises(ValueError):create_cart_study(bpy.context.collection,name="Existing")
        self.assertEqual(n,len(bpy.data.objects));self.assertEqual(s["root"],bpy.data.objects["Existing_Root"])
        self.assertEqual(before,(scene.frame_start,scene.frame_end,scene.camera,scene.render.fps))
    def test_invalid(self):
        for args in [{"name":"bad name"},{"wheel_radius":0},{"body_length":float("nan")},{"body_width":0},
                     {"wheel_radius":.55,"body_length":.8},{"distance":8,"wheel_radius":.1,"frame_end":13},{"frame_end":1000},{"create_plane":1}]:
            with self.assertRaises(ValueError):create_cart_study(bpy.context.collection,**args)
        with self.assertRaises(ValueError):create_cart_study(None)
if __name__=="__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    if not result.wasSuccessful():raise SystemExit(1)
