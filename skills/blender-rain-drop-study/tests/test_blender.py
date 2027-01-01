import sys,unittest
sys.dont_write_bytecode = True
from pathlib import Path
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import rain_study as r
class BlenderTests(unittest.TestCase):
    def test_isolation_and_actual_keyframes(self):
        startup=bpy.context.scene
        snapshot=[(o.name,tuple(o.location),tuple(o.scale),o.type) for o in startup.objects]
        with self.assertRaises(ValueError):r.create_study(authorized=False)
        self.assertIsNone(bpy.data.scenes.get(r.SCENE_NAME))
        with self.assertRaises(ValueError):r.create_study(authorized=True,drops=[])
        self.assertIsNone(bpy.data.scenes.get(r.SCENE_NAME))
        scene,sets,c=r.create_study(authorized=True)
        self.assertEqual(bpy.context.scene,startup)
        self.assertEqual(snapshot,[(o.name,tuple(o.location),tuple(o.scale),o.type) for o in startup.objects])
        self.assertEqual(scene.render.threads,2);self.assertEqual(scene.cycles.samples,8)
        self.assertEqual(scene.camera.animation_data,None)
        self.assertEqual(scene.objects["Stationary_Receiving_Surface"].animation_data,None)
        with self.assertRaises(ValueError):r.create_study(authorized=True)
        camera=scene.camera.matrix_world.copy()
        try:
            bpy.context.window.scene=scene
            for f in range(1,c["frames"]+1):
                scene.frame_set(f);bpy.context.view_layer.update()
                dg=bpy.context.evaluated_depsgraph_get()
                self.assertEqual(scene.camera.matrix_world,camera)
                for d,items in zip(c["drops"],sets):
                    for o,expected in [(items["drop"],r.drop_pose(d,f,c)),(items["ring"],r.ripple_pose(d,f,c))]+[(o,r.splash_pose(d,f,c,j)) for j,o in enumerate(items["splash"])]:
                        ev=o.evaluated_get(dg)
                        self.assertEqual(ev.hide_render,not expected["visible"])
                        self.assertLess((ev.location-Vector(expected["location"])).length,1e-5)
                        self.assertLess((ev.scale-Vector(expected["scale"])).length,1e-5)
                        bottom=min((ev.matrix_world@Vector(v)).z for v in ev.bound_box)
                        self.assertGreaterEqual(bottom,-1e-6)
                    if f==d[3]:
                        ev=items["drop"].evaluated_get(dg)
                        self.assertAlmostEqual(min((ev.matrix_world@Vector(v)).z for v in ev.bound_box),0,places=6)
        finally:bpy.context.window.scene=startup
if __name__=="__main__":
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(BlenderTests))
    if not result.wasSuccessful():raise RuntimeError("actual rain motion tests failed")
