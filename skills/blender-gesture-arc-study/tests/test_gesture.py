"""Synthetic articulated movement tests; optional fixed-camera preview."""
import math
import os
from pathlib import Path
import sys
sys.dont_write_bytecode = True
import unittest
import bpy
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from gesture_arc import create_gesture_study

def position(obj,frame):
    bpy.context.scene.frame_set(frame)
    ev=obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return tuple(ev.matrix_world.translation)

class GestureTests(unittest.TestCase):
    def test_joint_chain_and_rest_return(self):
        r=create_gesture_study(bpy.context.collection,name="Motion",mode="point",frame_end=81,key_step=1)
        f=r["extension_frame"];g=r["return_frame"];root=r["root"];end=r["end_effector"]
        a=position(end,1);b=position(end,f);c=position(end,g);d=position(end,81)
        self.assertGreater(math.dist(a,b),.25);self.assertLess(math.dist(b,c),1e-6)
        self.assertLess(math.dist(a,d),1e-6)
        for t in (1,10,f,g,81):
            self.assertEqual(position(root,t),(0,0,0))
            self.assertAlmostEqual(math.dist(position(r["shoulder"],t),position(r["elbow"],t)),.85,places=5)
            self.assertAlmostEqual(math.dist(position(r["elbow"],t),position(end,t)),.76,places=5)

    def test_smooth_acceleration_and_deceleration(self):
        r=create_gesture_study(bpy.context.collection,name="Ease",frame_end=81,key_step=1)
        end=r["end_effector"];f=r["extension_frame"]
        points=[position(end,k) for k in range(1,f+1)]
        speeds=[math.dist(a,b) for a,b in zip(points,points[1:])]
        self.assertLess(speeds[0],max(speeds)*.2)
        self.assertLess(speeds[-1],max(speeds)*.2)
        self.assertGreater(max(speeds),.005)
        self.assertLess(max(speeds),.15)

    def test_repeatable_paths_and_modes(self):
        a=create_gesture_study(bpy.context.collection,name="RepA",mode="reach")
        b=create_gesture_study(bpy.context.collection,name="RepB",mode="reach")
        c=create_gesture_study(bpy.context.collection,name="RepC",mode="point")
        for frame in (1,18,50,96):
            self.assertEqual(position(a["end_effector"],frame),position(b["end_effector"],frame))
        # The pointing hand proxy mesh has a distinct silhouette, independent of the arm path.
        av=[tuple(v.co) for v in bpy.data.objects["RepA_FingerProxy"].data.vertices]
        cv=[tuple(v.co) for v in bpy.data.objects["RepC_FingerProxy"].data.vertices]
        self.assertNotEqual(av,cv)

    def test_no_overwrite_or_scene_change(self):
        r=create_gesture_study(bpy.context.collection,name="Existing")
        n=len(bpy.data.objects);scene=bpy.context.scene
        before=(scene.frame_start,scene.frame_end,scene.render.fps,scene.camera)
        with self.assertRaises(ValueError):create_gesture_study(bpy.context.collection,name="Existing")
        self.assertEqual(n,len(bpy.data.objects));self.assertEqual(r["root"],bpy.data.objects["Existing_Root"])
        self.assertEqual(before,(scene.frame_start,scene.frame_end,scene.render.fps,scene.camera))

    def test_invalid(self):
        for args in [{"name":"bad name"},{"mode":"walk"},{"upper_length":0},{"forearm_length":float("nan")},
                     {"thickness":1},{"rest_shoulder":121},{"target_elbow":-151},{"frame_end":2},
                     {"frame_end":1000},{"hold_fraction":.9},{"frame_end":30,"key_step":8},
                     {"target_shoulder":45,"target_elbow":-80}]:
            with self.assertRaises(ValueError):create_gesture_study(bpy.context.collection,**args)
        with self.assertRaises(ValueError):create_gesture_study(None)

def render_three(folder):
    if not folder.is_dir() or any(folder.iterdir()):raise ValueError("Use an existing empty output folder")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene;scene.render.engine="CYCLES";scene.cycles.samples=10
    scene.cycles.use_denoising=False;scene.cycles.device="CPU";scene.cycles.seed=0;scene.cycles.use_animated_seed=False
    scene.render.threads_mode="FIXED";scene.render.threads=2
    scene.render.resolution_x=160;scene.render.resolution_y=120;scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG";scene.render.image_settings.compression=35
    scene.world=bpy.data.worlds.new("Synthetic neutral world");scene.world.use_nodes=True
    bg=scene.world.node_tree.nodes["Background"];bg.inputs[0].default_value=(.18,.21,.25,1);bg.inputs[1].default_value=.32
    result=create_gesture_study(bpy.context.collection,name="OnlySynthetic",mode="point",frame_end=81,key_step=1)
    target=Vector((.8,0,0))
    bpy.ops.object.camera_add(location=(.8,-6,.45))
    cam=bpy.context.object;cam.rotation_euler=(target-cam.location).to_track_quat("-Z","Y").to_euler()
    cam.data.type="ORTHO";cam.data.ortho_scale=2.4;scene.camera=cam
    bpy.ops.object.light_add(type="AREA",location=(-1,-4,3))
    light=bpy.context.object;light.data.energy=500;light.data.size=3
    light.rotation_euler=(target-light.location).to_track_quat("-Z","Y").to_euler()
    matrix=cam.matrix_world.copy();images=[]
    for i,frame in enumerate((1,result["extension_frame"],81)):
        scene.frame_set(frame);assert cam.matrix_world==matrix
        path=folder/f"synthetic_{i}.png";scene.render.filepath=str(path);bpy.ops.render.render(write_still=True)
        assert 0<path.stat().st_size<20*1024*1024
        image=bpy.data.images.load(str(path),check_existing=False);assert tuple(image.size)==(160,120)
        images.append(list(image.pixels))
    def diff(a,b):return sum(abs(a[k]-b[k]) for k in range(len(a)) if k%4!=3)/(160*120*3)
    motion=diff(images[0],images[1]);returned=diff(images[0],images[2])
    assert motion>.006 and returned<.001,(motion,returned)
    print("Fixed camera extension/return pixel differences:",motion,returned)

if __name__=="__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(GestureTests))
    if not result.wasSuccessful():raise SystemExit(1)
    if os.environ.get("GESTURE_TEST_RENDER_DIR"):render_three(Path(os.environ["GESTURE_TEST_RENDER_DIR"]))
