import math
from pathlib import Path
import sys
sys.dont_write_bytecode = True
import unittest
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from orbit import create_orbit_study,intended_target

def state(s,frame,subframe=0):
    bpy.context.scene.frame_set(frame,subframe=subframe)
    cam=s["camera"].evaluated_get(bpy.context.evaluated_depsgraph_get())
    p=cam.matrix_world.translation
    look=cam.matrix_world.to_quaternion()@Vector((0,0,-1))
    target=intended_target(s,frame+subframe)
    return p,(target-p).length,look.dot((target-p).normalized())

class Tests(unittest.TestCase):
    def test_radius_and_aim_fixed_and_moving(self):
        for i,end in enumerate((None,(.7,-.2,1.5))):
            s=create_orbit_study(bpy.context.collection,name=f"Motion{i}",radius=4.2,
                                 target_start=(0,0,1.1),target_end=end,start_angle=-170,arc_degrees=280,frame_end=81)
            for f in range(1,82,4):
                p,r,aim=state(s,f);self.assertAlmostEqual(r,4.2,places=5);self.assertGreater(aim,.99999)
            # Dense keys approximate the orbit at fractional frames, not exact radius.
            p,r,aim=state(s,38,.5);self.assertLess(abs(r-4.2),.012);self.assertGreater(aim,.999)
    def test_curvature_ease_and_direction(self):
        s=create_orbit_study(bpy.context.collection,name="Curve",radius=3,start_angle=0,arc_degrees=90,elevation=0,frame_end=81)
        points=[state(s,f)[0].copy() for f in range(1,82)]
        self.assertLess((points[0]-Vector((3,0,1.2))).length,.0001)
        self.assertLess((points[-1]-Vector((0,3,1.2))).length,.0001)
        self.assertGreater((points[40]-(points[0]+points[-1])*.5).length,.8)
        speeds=[(a-b).length for a,b in zip(points,points[1:])]
        self.assertLess(speeds[0],max(speeds)*.10);self.assertLess(speeds[-1],max(speeds)*.10)
        reverse=create_orbit_study(bpy.context.collection,name="Reverse",radius=3,start_angle=0,arc_degrees=-90,elevation=0,frame_end=81)
        self.assertLess((state(reverse,81)[0]-Vector((0,-3,1.2))).length,.0001)
    def test_repeatability(self):
        a=create_orbit_study(bpy.context.collection,name="RepeatA");b=create_orbit_study(bpy.context.collection,name="RepeatB")
        self.assertEqual(tuple(state(a,40)[0]),tuple(state(b,40)[0]))
    def test_no_mutation_or_overwrite(self):
        scene=bpy.context.scene;settings=(scene.frame_start,scene.frame_end,scene.render.fps,scene.camera)
        a=create_orbit_study(bpy.context.collection,name="Existing");n=len(bpy.data.objects)
        with self.assertRaises(ValueError):create_orbit_study(bpy.context.collection,name="Existing")
        self.assertEqual(n,len(bpy.data.objects));self.assertEqual(settings,(scene.frame_start,scene.frame_end,scene.render.fps,scene.camera))
        self.assertEqual(a["camera"],bpy.data.objects["Existing"])
    def test_invalid(self):
        for args in [{"name":"bad name"},{"radius":0},{"target_start":(0,float("nan"),0)},{"target_end":(1,2)},
                     {"arc_degrees":0},{"arc_degrees":360,"frame_end":13},{"elevation":80},{"lens_mm":101},{"frame_end":1000}]:
            with self.assertRaises(ValueError):create_orbit_study(bpy.context.collection,**args)
        with self.assertRaises(ValueError):create_orbit_study(None)

if __name__=="__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    if not result.wasSuccessful():raise SystemExit(1)
