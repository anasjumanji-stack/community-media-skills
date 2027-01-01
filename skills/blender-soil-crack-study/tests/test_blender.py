import sys,unittest
sys.dont_write_bytecode = True
from pathlib import Path
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import soil_crack as s
class BlenderTests(unittest.TestCase):
    def test_actual_evaluated_seam_and_isolation(self):
        startup=bpy.context.scene
        baseline=[(o.name,tuple(o.location),tuple(o.scale),o.type) for o in startup.objects]
        with self.assertRaises(ValueError):s.create_study(authorized=False)
        self.assertIsNone(bpy.data.scenes.get(s.SCENE_NAME))
        with self.assertRaises(ValueError):s.create_study(authorized=True,gap=10)
        self.assertIsNone(bpy.data.scenes.get(s.SCENE_NAME))
        scene,tiles,c=s.create_study(authorized=True)
        self.assertEqual(bpy.context.scene,startup)
        self.assertEqual(baseline,[(o.name,tuple(o.location),tuple(o.scale),o.type) for o in startup.objects])
        self.assertEqual(scene.render.threads,2);self.assertEqual(scene.cycles.samples,8)
        self.assertEqual(scene.camera.animation_data,None)
        self.assertIsNone(scene.objects["Stationary_Subsoil_Plane"].animation_data)
        with self.assertRaises(ValueError):s.create_study(authorized=True)
        try:
            bpy.context.window.scene=scene
            scene.frame_set(1);bpy.context.view_layer.update()
            fixed_camera=scene.camera.matrix_world.copy()
            for f in range(1,c["frames"]+1):
                scene.frame_set(f);bpy.context.view_layer.update()
                self.assertEqual(scene.camera.matrix_world,fixed_camera)
                dg=bpy.context.evaluated_depsgraph_get();positions={}
                for name,item in tiles.items():
                    ev=item["object"].evaluated_get(dg);me=ev.to_mesh()
                    positions[name]=[ev.matrix_world @ me.vertices[i].co for i in item["seam_indices"]]
                    ev.to_mesh_clear()
                for l,r in zip(positions["Left"],positions["Right"]):
                    self.assertAlmostEqual(r.x-l.x,s.gap_at(f,c),places=6)
                    self.assertAlmostEqual(r.y,l.y,places=6)
                    self.assertAlmostEqual(r.z,l.z,places=6)
                    self.assertAlmostEqual(l.z,0,places=6)
                    self.assertGreaterEqual(r.x-l.x,-1e-7)
        finally:bpy.context.window.scene=startup
if __name__=="__main__":
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(BlenderTests))
    if not result.wasSuccessful():raise RuntimeError("soil geometry test failed")
