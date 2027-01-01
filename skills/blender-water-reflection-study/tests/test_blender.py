import sys,unittest
sys.dont_write_bytecode = True
from pathlib import Path
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import water_reflection as w
class BlenderTests(unittest.TestCase):
    def test_actual_material_fixed_geometry_and_isolation(self):
        startup=bpy.context.scene
        snapshot=[(o.name,tuple(o.location),tuple(o.rotation_euler),o.type) for o in startup.objects]
        with self.assertRaises(ValueError):w.create_study(authorized=False)
        self.assertIsNone(bpy.data.scenes.get(w.SCENE_NAME))
        with self.assertRaises(ValueError):w.create_study(authorized=True,rough=.99)
        self.assertIsNone(bpy.data.scenes.get(w.SCENE_NAME))
        scene,water,surface,subjects,c=w.create_study(authorized=True)
        self.assertEqual(bpy.context.scene,startup)
        self.assertEqual(snapshot,[(o.name,tuple(o.location),tuple(o.rotation_euler),o.type) for o in startup.objects])
        self.assertEqual(scene.render.threads,2);self.assertEqual(scene.cycles.samples,16)
        self.assertEqual(len(subjects),4);self.assertEqual(len(surface.data.vertices),4)
        self.assertTrue(all(v.co.z==0 for v in surface.data.vertices))
        self.assertTrue(all(o.animation_data is None for o in scene.objects))
        node=water.node_tree.nodes.get("Principled BSDF")
        self.assertAlmostEqual(node.inputs["IOR"].default_value,c["ior"],places=6)
        self.assertEqual(node.inputs["Metallic"].default_value,0)
        self.assertAlmostEqual(node.inputs["Transmission Weight"].default_value,c["transmission"],places=6)
        self.assertFalse(any(n.type=="TEX_IMAGE" for n in water.node_tree.nodes))
        old={k:(tuple(x.default_value) if hasattr(x.default_value,"__len__") else x.default_value) for k,x in [(v.name,v) for v in node.inputs] if hasattr(x,"default_value") and k!="Roughness"}
        fixed=[(o.name,tuple(o.location),tuple(o.rotation_euler),tuple(o.scale),o.type) for o in scene.objects]
        w.set_variant(scene,water,c,"rough")
        self.assertAlmostEqual(node.inputs["Roughness"].default_value,c["rough"],places=6)
        new={k:(tuple(x.default_value) if hasattr(x.default_value,"__len__") else x.default_value) for k,x in [(v.name,v) for v in node.inputs] if hasattr(x,"default_value") and k!="Roughness"}
        self.assertEqual(old,new)
        self.assertEqual(fixed,[(o.name,tuple(o.location),tuple(o.rotation_euler),tuple(o.scale),o.type) for o in scene.objects])
        w.set_variant(scene,water,c,"smooth")
        self.assertAlmostEqual(node.inputs["Roughness"].default_value,c["smooth"],places=6)
        with self.assertRaises(ValueError):w.set_variant(startup,water,c,"rough")
        with self.assertRaises(ValueError):w.set_variant(scene,water,c,"unknown")
        with self.assertRaises(ValueError):w.create_study(authorized=True)
if __name__=="__main__":
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(BlenderTests))
    if not result.wasSuccessful():raise RuntimeError("reflection structural test failed")
