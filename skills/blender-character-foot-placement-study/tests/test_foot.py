import math
from pathlib import Path
import sys,unittest
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from foot_placement import create_foot_study

def sample(s,f,sub=0):
    bpy.context.scene.frame_set(f,subframe=sub);d=bpy.context.evaluated_depsgraph_get()
    def p(key):return tuple(s[key].evaluated_get(d).matrix_world.translation)
    foot=s["foot"].evaluated_get(d)
    minz=min((foot.matrix_world @ v.co).z for v in foot.data.vertices)
    up=foot.matrix_world.to_quaternion()@Vector((0,0,1))
    return p("contact"),p("pelvis"),p("hip"),p("knee"),p("ankle"),minz,up
class Tests(unittest.TestCase):
    def test_exact_evaluated_planned_targets_and_links(self):
        s=create_foot_study(bpy.context.collection,name="Motion",forward=.42,step_height=.12)
        for f,row in s["plan"].items():
            p,pelvis,hip,knee,ankle,z,up=sample(s,f)
            self.assertLess(math.dist(p,row["target"]),2e-6)
            self.assertEqual(pelvis,tuple(s["pelvis"].location))
            self.assertAlmostEqual(math.dist(hip,knee),s["link_length"],places=6)
            self.assertAlmostEqual(math.dist(knee,ankle),s["link_length"],places=6)
            self.assertGreater(up.dot(Vector((0,0,1))),.99999)
            self.assertAlmostEqual(z,p[2],places=5)
    def test_platform_contact_and_lift(self):
        s=create_foot_study(bpy.context.collection,name="Steps")
        for f,i in ((s["leave"],0),(s["land"],1)):
            p,*_=sample(s,f);m=s["markers"][i];platform=s["platforms"][i]
            self.assertLess(math.dist(p,tuple(m.matrix_world.translation)),2e-6)
            top=max((platform.matrix_world @ v.co).z for v in platform.data.vertices)
            self.assertAlmostEqual(p[2],top,places=5)
        mid=(s["leave"]+s["land"])//2
        self.assertGreater(sample(s,mid)[0][2],.12)
    def test_reach_rejected_before_creation(self):
        n=len(bpy.data.objects);mesh_n=len(bpy.data.meshes);mat_n=len(bpy.data.materials)
        with self.assertRaises(ValueError):create_foot_study(bpy.context.collection,name="Unreachable",forward=.68,step_height=0)
        self.assertEqual((n,mesh_n,mat_n),(len(bpy.data.objects),len(bpy.data.meshes),len(bpy.data.materials)))
    def test_repeatability_and_no_mutation(self):
        scene=bpy.context.scene;before=(scene.frame_start,scene.frame_end,scene.camera,scene.render.fps)
        a=create_foot_study(bpy.context.collection,name="RepA");b=create_foot_study(bpy.context.collection,name="RepB")
        self.assertEqual(sample(a,42)[0],sample(b,42)[0])
        n=len(bpy.data.objects)
        with self.assertRaises(ValueError):create_foot_study(bpy.context.collection,name="RepA")
        self.assertEqual(n,len(bpy.data.objects));self.assertEqual(before,(scene.frame_start,scene.frame_end,scene.camera,scene.render.fps))
    def test_invalid(self):
        for args in [{"name":"bad name"},{"scale":0},{"forward":.2},{"step_height":float("nan")},
                     {"lift":.3},{"frame_end":20},{"frame_end":1000}]:
            with self.assertRaises(ValueError):create_foot_study(bpy.context.collection,**args)
        with self.assertRaises(ValueError):create_foot_study(None)
if __name__=="__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    if not result.wasSuccessful():raise SystemExit(1)
