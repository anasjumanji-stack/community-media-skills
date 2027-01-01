"""Neutral synthetic tests for evaluated shapes and optional actual tiny renders."""
import math
import os
from pathlib import Path
import sys
sys.dont_write_bytecode = True
import unittest
import bpy

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from expression_study import create_expression_study

def vertices_at(obj,frame):
    bpy.context.scene.frame_set(frame)
    ob=obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return [tuple(v.co) for v in ob.data.vertices]

def height(points):
    return max(v[2] for v in points)-min(v[2] for v in points)

class ExpressionTests(unittest.TestCase):
    def test_blink_geometry_and_reopening(self):
        r=create_expression_study(bpy.context.collection,name="BlinkTest",seed=5,frame_end=81,blink_frames=(21,61))
        for eye in r["eyes"]:
            x=vertices_at(eye,17);y=vertices_at(eye,21);z=vertices_at(eye,25)
            self.assertLess(height(y),height(x)*.05)
            self.assertEqual(x,z)
        self.assertEqual(vertices_at(r["head"],17),vertices_at(r["head"],21))

    def test_distinct_expression_geometry(self):
        r=create_expression_study(bpy.context.collection,name="PoseTest",seed=5,frame_end=101,blink_frames=())
        for obj in [r["mouth"],*r["brows"]]:
            a=vertices_at(obj,1); b=vertices_at(obj,24); c=vertices_at(obj,48); d=vertices_at(obj,73); e=vertices_at(obj,101)
            self.assertEqual(a,c);self.assertEqual(a,e)
            self.assertGreater(max(math.dist(v,w) for v,w in zip(a,b)),.035)
            self.assertGreater(max(math.dist(v,w) for v,w in zip(b,d)),.035)

    def test_repeatability_and_disabled_blink(self):
        a=create_expression_study(bpy.context.collection,name="Seed1",seed=8,blink_frames=())
        b=create_expression_study(bpy.context.collection,name="Seed2",seed=8,blink_frames=())
        c=create_expression_study(bpy.context.collection,name="Seed3",seed=9,blink_frames=())
        self.assertEqual(vertices_at(a["eyes"][0],20),vertices_at(b["eyes"][0],20))
        self.assertEqual(vertices_at(a["eyes"][0],1),vertices_at(a["eyes"][0],20))
        self.assertNotEqual(vertices_at(a["eyes"][0],20),vertices_at(c["eyes"][0],20))

    def test_no_overwrite_or_scene_changes(self):
        r=create_expression_study(bpy.context.collection,name="Existing")
        count=len(bpy.data.objects);s=bpy.context.scene
        settings=(s.frame_start,s.frame_end,s.render.fps,s.camera)
        with self.assertRaises(ValueError):create_expression_study(bpy.context.collection,name="Existing")
        self.assertEqual(len(bpy.data.objects),count)
        self.assertEqual((s.frame_start,s.frame_end,s.render.fps,s.camera),settings)
        self.assertEqual(r["head"],bpy.data.objects["Existing_Head"])

    def test_invalid(self):
        for args in [{"seed":True},{"name":"bad name"},{"frame_end":2},{"frame_end":1000},
                     {"blink_half_width":0},{"blink_frames":(1,)},{"blink_frames":(20,22)},
                     {"blink_frames":(True,)},{"blink_frames":[20]*25}]:
            with self.assertRaises(ValueError):create_expression_study(bpy.context.collection,**args)
        with self.assertRaises(ValueError):create_expression_study(None)

def render_study(folder):
    if not folder.is_dir() or any(folder.iterdir()):
        raise ValueError("Use an existing empty output directory")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    s.render.engine="CYCLES";s.cycles.samples=10;s.cycles.use_denoising=False;s.cycles.device="CPU"
    s.cycles.seed=0;s.cycles.use_animated_seed=False
    s.render.threads_mode="FIXED";s.render.threads=2
    s.render.resolution_x=160;s.render.resolution_y=160;s.render.resolution_percentage=100
    s.render.image_settings.file_format="PNG";s.render.image_settings.compression=35
    s.world=bpy.data.worlds.new("Synthetic neutral world");s.world.use_nodes=True
    s.world.node_tree.nodes["Background"].inputs[0].default_value=(.17,.20,.23,1)
    s.world.node_tree.nodes["Background"].inputs[1].default_value=.3
    create_expression_study(bpy.context.collection,name="OnlySynthetic",seed=15,frame_end=101,blink_frames=(12,82))
    bpy.ops.object.camera_add(location=(0,-6,1.16))
    camera=bpy.context.object;camera.rotation_euler=(0,0,0)
    target=(0,0,1.16)
    from mathutils import Vector
    camera.rotation_euler=(Vector(target)-camera.location).to_track_quat("-Z","Y").to_euler()
    camera.data.type="ORTHO";camera.data.ortho_scale=2.4;s.camera=camera
    bpy.ops.object.light_add(type="AREA",location=(-3,-4,4))
    l=bpy.context.object;l.data.energy=700;l.data.size=4
    l.rotation_euler=(Vector(target)-l.location).to_track_quat("-Z","Y").to_euler()
    matrix=camera.matrix_world.copy();images=[]
    for i,frame in enumerate((1,12,24,73)):
        s.frame_set(frame);assert camera.matrix_world==matrix
        path=folder/f"synthetic_{i}.png";s.render.filepath=str(path)
        bpy.ops.render.render(write_still=True)
        image=bpy.data.images.load(str(path),check_existing=False)
        assert tuple(image.size)==(160,160)
        assert 0<path.stat().st_size<20*1024*1024
        images.append(list(image.pixels))
    # Pixel differences in images with unchanged camera and RNG; exact shape motion checked above.
    def diff(a,b):return sum(abs(a[k]-b[k]) for k in range(len(a)) if k%4!=3)/(160*160*3)
    measured=[diff(images[0],im) for im in images[1:]]
    assert min(measured)>.001,measured
    print("Fixed camera pixel differences:",measured)

if __name__=="__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(ExpressionTests))
    if not result.wasSuccessful():raise SystemExit(1)
    if os.environ.get("EXPRESSION_TEST_RENDER_DIR"):render_study(Path(os.environ["EXPRESSION_TEST_RENDER_DIR"]))
