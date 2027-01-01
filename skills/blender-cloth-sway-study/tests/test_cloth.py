"""Synthetic geometry and internal displacement tests, optional tiny fixed camera render."""
import math
import os
from pathlib import Path
import sys
sys.dont_write_bytecode = True
import unittest
import bpy

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from cloth_sway import create_cloth_study

def at(obj,frame):
    bpy.context.scene.frame_set(frame)
    ev=obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return [tuple(v.co) for v in ev.data.vertices]

class ClothTests(unittest.TestCase):
    def test_pinned_interior_and_smoothness(self):
        cloth=create_cloth_study(bpy.context.collection,name="Moving",seed=7,cols=24,rows=12,
                                 cycles=1,frame_end=81)
        matrix=cloth.matrix_world.copy()
        a,b,c=[at(cloth,f) for f in (1,21,41)]
        self.assertEqual(len(a),25*13)
        self.assertEqual(len(cloth.data.polygons),24*12)
        for i in range(0,len(a),25):
            self.assertEqual(a[i],b[i]);self.assertEqual(a[i],c[i])
            self.assertEqual(a[i][0],0);self.assertEqual(a[i][1],0)
        self.assertGreater(max(math.dist(p,q) for p,q in zip(a,b)),.15)
        self.assertGreater(max(math.dist(p,q) for p,q in zip(a,c)),.15)
        delta=[tuple(q[k]-p[k] for k in range(3)) for p,q in zip(a,b)]
        # Neighbor displacements remain bounded, with no isolated vertex jumps.
        adj=[math.dist(delta[j*25+i],delta[j*25+i+1]) for j in range(13) for i in range(24)]
        self.assertLess(max(adj),.30)
        self.assertEqual(cloth.matrix_world,matrix)

    def test_repeatability(self):
        a=create_cloth_study(bpy.context.collection,name="Seed1",seed=6)
        b=create_cloth_study(bpy.context.collection,name="Seed2",seed=6)
        c=create_cloth_study(bpy.context.collection,name="Seed3",seed=7)
        self.assertEqual(at(a,25),at(b,25))
        self.assertNotEqual(at(a,25),at(c,25))

    def test_zero_motion(self):
        a=create_cloth_study(bpy.context.collection,name="Still",strength=0)
        self.assertEqual(at(a,1),at(a,23))

    def test_no_mutation(self):
        obj=create_cloth_study(bpy.context.collection,name="Existing")
        scene=bpy.context.scene;initial=(scene.frame_start,scene.frame_end,scene.render.fps,scene.camera)
        n=len(bpy.data.objects);mesh=obj.data
        with self.assertRaises(ValueError):
            create_cloth_study(bpy.context.collection,name="Existing")
        self.assertEqual(n,len(bpy.data.objects));self.assertEqual(mesh,obj.data)
        self.assertEqual(initial,(scene.frame_start,scene.frame_end,scene.render.fps,scene.camera))

    def test_invalid(self):
        for args in [{"seed":True},{"cols":97},{"rows":65},{"height":0},{"width":float("nan")},
                     {"strength":.26},{"waves":3,"cols":8},{"cycles":8,"frame_end":10},
                     {"frame_end":10000},{"key_step":0},{"name":"bad name"}]:
            with self.assertRaises(ValueError):create_cloth_study(bpy.context.collection,**args)
        with self.assertRaises(ValueError):create_cloth_study(None)

def render_pair(folder):
    if not folder.is_dir() or any(folder.iterdir()):
        raise ValueError("Use an existing empty local output directory")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene;s.render.engine="CYCLES";s.cycles.samples=10;s.cycles.use_denoising=False
    s.cycles.device="CPU";s.cycles.seed=0;s.cycles.use_animated_seed=False
    s.render.threads_mode="FIXED";s.render.threads=2
    s.render.resolution_x=160;s.render.resolution_y=120;s.render.resolution_percentage=100
    s.render.image_settings.file_format="PNG";s.render.image_settings.compression=35
    s.world=bpy.data.worlds.new("Neutral synthetic world");s.world.use_nodes=True
    bg=s.world.node_tree.nodes["Background"];bg.inputs[0].default_value=(.20,.23,.26,1);bg.inputs[1].default_value=.3
    create_cloth_study(bpy.context.collection,name="OnlySynthetic",seed=12,width=2.3,height=1.1,
                       cols=32,rows=16,strength=.20,waves=1.15,cycles=1,frame_end=81)
    bpy.ops.mesh.primitive_cylinder_add(vertices=24,radius=.035,depth=1.55,location=(0,0,-.58))
    pole=bpy.context.object;mat=bpy.data.materials.new("Static synthetic anchor");mat.diffuse_color=(.15,.17,.18,1)
    pole.data.materials.append(mat)
    from mathutils import Vector
    target=Vector((1.1,0,-.52))
    bpy.ops.object.camera_add(location=(3.5,-4.8,1.2))
    cam=bpy.context.object;cam.rotation_euler=(target-cam.location).to_track_quat("-Z","Y").to_euler()
    cam.data.type="ORTHO";cam.data.ortho_scale=3.0;s.camera=cam
    bpy.ops.object.light_add(type="AREA",location=(-1,-4,4))
    light=bpy.context.object;light.data.energy=650;light.data.shape="DISK";light.data.size=3
    light.rotation_euler=(target-light.location).to_track_quat("-Z","Y").to_euler()
    transform=cam.matrix_world.copy();images=[]
    for i,frame in enumerate((21,61)):
        s.frame_set(frame);assert cam.matrix_world==transform
        path=folder/f"synthetic_{i}.png";s.render.filepath=str(path);bpy.ops.render.render(write_still=True)
        assert 0<path.stat().st_size<20*1024*1024
        image=bpy.data.images.load(str(path),check_existing=False);assert tuple(image.size)==(160,120)
        images.append(list(image.pixels))
    diff=sum(abs(images[0][k]-images[1][k]) for k in range(len(images[0])) if k%4!=3)/(160*120*3)
    assert diff>.003,diff
    print("Fixed camera cloth pixel difference:",diff)

if __name__=="__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(ClothTests))
    if not result.wasSuccessful():raise SystemExit(1)
    if os.environ.get("CLOTH_TEST_RENDER_DIR"):render_pair(Path(os.environ["CLOTH_TEST_RENDER_DIR"]))
