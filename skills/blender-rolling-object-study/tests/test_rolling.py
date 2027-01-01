"""Actual evaluated kinematic tests and optional fixed-camera synthetic PNGs."""
import math
import os
from pathlib import Path
import sys
sys.dont_write_bytecode = True
import unittest
import bpy
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from rolling_object import create_rolling_study

def evaluate(study,frame):
    bpy.context.scene.frame_set(frame)
    deps=bpy.context.evaluated_depsgraph_get()
    root=study["root"].evaluated_get(deps);sphere=study["sphere"].evaluated_get(deps)
    center=tuple(root.matrix_world.translation)
    return center,float(sphere.rotation_euler[1]),[tuple(sphere.matrix_world @ v.co) for v in sphere.data.vertices]

class RollingTests(unittest.TestCase):
    def test_angle_distance_and_contact(self):
        s=create_rolling_study(bpy.context.collection,name="Motion",radius=.22,distance=3.0,speed=.75,fps=24,direction=31)
        start=s["frame_start"];end=s["frame_end"];a,angle,_=evaluate(s,start)
        self.assertAlmostEqual(angle,0)
        self.assertGreater(s["angle_radians"],2*math.pi)
        for f in (start,start+13,(start+end)//2,end-11,end):
            p,angle,verts=evaluate(s,f)
            expected=3.0*(f-start)/(end-start)
            self.assertAlmostEqual(math.dist(a,p),expected,places=5)
            self.assertAlmostEqual(angle,expected/.22,places=5)
            self.assertAlmostEqual(p[2],.22,places=6)
            # Polygon approximation must not penetrate; nearest sample stays near the plane.
            clear=min(v[2] for v in verts)
            self.assertGreaterEqual(clear,-1e-5);self.assertLess(clear,.002)
        p,angle,_=evaluate(s,end)
        self.assertAlmostEqual(p[0],3*math.cos(math.radians(31)),places=5)
        self.assertAlmostEqual(p[1],3*math.sin(math.radians(31)),places=5)

    def test_rotation_axis_and_speed(self):
        s=create_rolling_study(bpy.context.collection,name="Speed",radius=.3,distance=1.7,speed=.71,fps=30,direction=-45)
        self.assertLessEqual(s["actual_speed"],.71+1e-9)
        first,last=s["frame_start"],s["frame_end"]
        self.assertAlmostEqual(s["actual_speed"],1.7*30/(last-first))
        a,aa,_=evaluate(s,first+3);b,ba,_=evaluate(s,first+4)
        self.assertAlmostEqual(math.dist(a,b)*30,s["actual_speed"],places=5)
        self.assertAlmostEqual((ba-aa)*.3,math.dist(a,b),places=6)
        # Global orientation of local roll Y points perpendicular to the path.
        axis=s["axis"].matrix_world.to_3x3() @ Vector((0,1,0))
        direction=Vector((math.cos(math.radians(-45)),math.sin(math.radians(-45)),0))
        self.assertAlmostEqual(axis.dot(direction),0,places=6)

    def test_no_plane_and_repeatability(self):
        a=create_rolling_study(bpy.context.collection,name="RepeatA",create_plane=False)
        b=create_rolling_study(bpy.context.collection,name="RepeatB",create_plane=False)
        self.assertIsNone(a["plane"])
        self.assertEqual(evaluate(a,12),evaluate(b,12))

    def test_no_overwrite_or_scene_mutation(self):
        s=create_rolling_study(bpy.context.collection,name="Existing")
        n=len(bpy.data.objects);scene=bpy.context.scene
        state=(scene.frame_start,scene.frame_end,scene.render.fps,scene.camera)
        with self.assertRaises(ValueError):create_rolling_study(bpy.context.collection,name="Existing")
        self.assertEqual(n,len(bpy.data.objects));self.assertEqual(s["sphere"],bpy.data.objects["Existing_Sphere"])
        self.assertEqual(state,(scene.frame_start,scene.frame_end,scene.render.fps,scene.camera))

    def test_invalid(self):
        for args in [{"name":"bad name"},{"radius":0},{"distance":11},{"speed":float("nan")},{"fps":61},
                     {"direction":361},{"frame_start":100000},{"create_plane":1},
                     {"distance":.1,"speed":5,"fps":12},{"distance":10,"speed":.05,"fps":60}]:
            with self.assertRaises(ValueError):create_rolling_study(bpy.context.collection,**args)
        with self.assertRaises(ValueError):create_rolling_study(None)

def render_pair(folder):
    if not folder.is_dir() or any(folder.iterdir()):raise ValueError("Use an existing empty output folder")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene;scene.render.engine="CYCLES";scene.cycles.samples=10
    scene.cycles.use_denoising=False;scene.cycles.device="CPU";scene.cycles.seed=0;scene.cycles.use_animated_seed=False
    scene.render.threads_mode="FIXED";scene.render.threads=2
    scene.render.resolution_x=160;scene.render.resolution_y=120;scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG";scene.render.image_settings.compression=35
    scene.world=bpy.data.worlds.new("Synthetic neutral world");scene.world.use_nodes=True
    bg=scene.world.node_tree.nodes["Background"];bg.inputs[0].default_value=(.18,.21,.25,1);bg.inputs[1].default_value=.3
    s=create_rolling_study(bpy.context.collection,name="OnlySynthetic",radius=.36,distance=1.7,speed=.60,fps=24)
    target=Vector((.85,0,.24))
    bpy.ops.object.camera_add(location=(.85,-5,2.25))
    cam=bpy.context.object;cam.rotation_euler=(target-cam.location).to_track_quat("-Z","Y").to_euler()
    cam.data.type="ORTHO";cam.data.ortho_scale=3.2;scene.camera=cam
    bpy.ops.object.light_add(type="AREA",location=(-1,-3,4))
    light=bpy.context.object;light.data.energy=550;light.data.size=3
    light.rotation_euler=(target-light.location).to_track_quat("-Z","Y").to_euler()
    matrix=cam.matrix_world.copy();images=[]
    for i,frame in enumerate((s["frame_start"],s["frame_end"])):
        scene.frame_set(frame);assert cam.matrix_world==matrix
        path=folder/f"synthetic_{i}.png";scene.render.filepath=str(path);bpy.ops.render.render(write_still=True)
        assert 0<path.stat().st_size<20*1024*1024
        image=bpy.data.images.load(str(path),check_existing=False);assert tuple(image.size)==(160,120)
        images.append(list(image.pixels))
    diff=sum(abs(images[0][k]-images[1][k]) for k in range(len(images[0])) if k%4!=3)/(160*120*3)
    assert diff>.006,diff
    print("Fixed camera rolling pixel difference:",diff)

if __name__=="__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(RollingTests))
    if not result.wasSuccessful():raise SystemExit(1)
    if os.environ.get("ROLL_TEST_RENDER_DIR"):render_pair(Path(os.environ["ROLL_TEST_RENDER_DIR"]))
