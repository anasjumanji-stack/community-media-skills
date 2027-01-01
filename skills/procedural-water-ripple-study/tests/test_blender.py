import sys
sys.dont_write_bytecode = True
import unittest
from pathlib import Path
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import ripple_study as r

class BlenderTests(unittest.TestCase):
    def test_actual_mesh_and_new_scene_isolation(self):
        startup=bpy.context.scene
        original=[(o.name,tuple(o.location),tuple(o.rotation_euler),o.type) for o in startup.objects]
        engine=startup.render.engine
        with self.assertRaises(ValueError):r.create_study(authorized=False)
        self.assertIsNone(bpy.data.scenes.get(r.SCENE_NAME))
        with self.assertRaises(ValueError):r.create_study(authorized=True,frames=1000)
        self.assertIsNone(bpy.data.scenes.get(r.SCENE_NAME))
        scene,pond,c=r.create_study(authorized=True)
        self.assertEqual(scene.render.threads,2)
        self.assertEqual(scene.render.resolution_x,128)
        self.assertEqual(scene.cycles.samples,8)
        self.assertEqual(scene.camera.animation_data,None)
        self.assertEqual(len(pond.data.shape_keys.key_blocks),c['frames']+1)
        self.assertEqual([ (o.name,tuple(o.location),tuple(o.rotation_euler),o.type) for o in startup.objects],original)
        self.assertEqual(startup.render.engine,engine)
        self.assertEqual(bpy.context.scene,startup)
        with self.assertRaises(ValueError):r.create_study(authorized=True)
        try:
            bpy.context.window.scene=scene
            coords=[]
            for frame in [1,13,25]:
                scene.frame_set(frame)
                bpy.context.view_layer.update()
                dg=bpy.context.evaluated_depsgraph_get()
                eo=pond.evaluated_get(dg); mesh=eo.to_mesh()
                z=[v.co.z for v in mesh.vertices]
                eo.to_mesh_clear()
                expected=r.sample_displacement(c,frame)
                self.assertLess(max(abs(a-b) for a,b in zip(z,expected)),1.0e-5)
                self.assertTrue(all(abs(x)<1e-7 for x in z[-c['segments']:]))
                coords.append(z)
            self.assertGreater(max(abs(a-b) for a,b in zip(coords[0],coords[1])),.03)
            self.assertGreater(max(abs(a-b) for a,b in zip(coords[1],coords[2])),.01)
        finally:bpy.context.window.scene=startup

if __name__=="__main__":
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(BlenderTests)
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    if not result.wasSuccessful():raise RuntimeError("Blender study tests failed")
