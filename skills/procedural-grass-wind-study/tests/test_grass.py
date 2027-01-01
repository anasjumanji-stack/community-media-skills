"""Synthetic Blender geometry/deformation tests and optional fixed-camera renders."""
import math
import os
from pathlib import Path
import sys
sys.dont_write_bytecode = True
import unittest
import bpy

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from grass_wind import create_grass_patch

def vertices_at(obj, frame):
    scene=bpy.context.scene
    scene.frame_set(frame)
    deps=bpy.context.evaluated_depsgraph_get()
    evaluated=obj.evaluated_get(deps)
    return [tuple(v.co) for v in evaluated.data.vertices]

class GrassTests(unittest.TestCase):
    def test_geometry_and_repeatability(self):
        a=create_grass_patch(bpy.context.collection,name="StudyA",count=10,seed=42)
        b=create_grass_patch(bpy.context.collection,name="StudyB",count=10,seed=42)
        c=create_grass_patch(bpy.context.collection,name="StudyC",count=10,seed=43)
        self.assertEqual(len(a.data.vertices),100)
        self.assertEqual(len(a.data.polygons),40)
        self.assertEqual(vertices_at(a,24),vertices_at(b,24))
        self.assertNotEqual(vertices_at(a,24),vertices_at(c,24))

    def test_internal_motion_and_roots_fixed(self):
        g=create_grass_patch(bpy.context.collection,name="Moving",count=17,seed=7,frame_end=81)
        transform=g.matrix_world.copy()
        a=vertices_at(g,1); b=vertices_at(g,21); c=vertices_at(g,41)
        roots=[i for i in range(len(a)) if i%10 in (0,1)]
        tips=[i for i in range(len(a)) if i%10 in (8,9)]
        for i in roots:
            self.assertEqual(a[i],b[i])
            self.assertEqual(a[i],c[i])
        self.assertGreater(max(math.dist(a[i],b[i]) for i in tips),.025)
        self.assertGreater(max(math.dist(a[i],c[i]) for i in tips),.025)
        self.assertEqual(g.matrix_world,transform)
        differences=[tuple(round(c[i][d]-a[i][d],4) for d in range(3)) for i in tips[::2]]
        self.assertGreater(len(set(differences)),8)

    def test_no_overwrite_or_scene_mutation(self):
        scene=bpy.context.scene
        fps=scene.render.fps; first=scene.frame_start; last=scene.frame_end
        existing=create_grass_patch(bpy.context.collection,name="Existing",count=4)
        count=len(bpy.data.objects); first_mesh=existing.data
        with self.assertRaises(ValueError):
            create_grass_patch(bpy.context.collection,name="Existing",count=5)
        self.assertEqual(len(bpy.data.objects),count)
        self.assertEqual(existing.data,first_mesh)
        self.assertEqual((scene.render.fps,scene.frame_start,scene.frame_end),(fps,first,last))

    def test_invalid(self):
        for args in [{"count":1601},{"seed":True},{"width":float("nan")},{"height":0},
                     {"wind_strength":2},{"frame_start":80,"frame_end":20},
                     {"frame_end":1000},{"frame_end":3,"cycles":8},{"name":"unsafe name"}]:
            with self.assertRaises(ValueError):
                create_grass_patch(bpy.context.collection,**args)
        with self.assertRaises(ValueError):
            create_grass_patch(None)

    def test_zero_wind(self):
        obj=create_grass_patch(bpy.context.collection,name="StillGrass",count=7,wind_strength=0)
        self.assertEqual(vertices_at(obj,1),vertices_at(obj,23))

def render_pair(folder):
    if not folder.is_dir() or any(folder.iterdir()):
        raise ValueError("Use an existing empty local output directory")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    s.render.engine="CYCLES"; s.cycles.samples=8; s.cycles.use_denoising=False; s.cycles.device="CPU"
    s.cycles.seed=0; s.cycles.use_animated_seed=False
    s.render.threads_mode="FIXED";s.render.threads=2
    s.render.resolution_x=160;s.render.resolution_y=120;s.render.resolution_percentage=100
    s.render.image_settings.file_format="PNG";s.render.image_settings.compression=35
    s.world=bpy.data.worlds.new("Neutral synthetic world");s.world.use_nodes=True
    s.world.node_tree.nodes["Background"].inputs[0].default_value=(.22,.25,.27,1)
    s.world.node_tree.nodes["Background"].inputs[1].default_value=.3
    create_grass_patch(bpy.context.collection,name="OnlySynthetic",seed=12,count=65,width=2.1,depth=1.0,height=.5,
                       wind_strength=.50,cycles=1,frame_end=81)
    bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.015))
    mat=bpy.data.materials.new("Plain synthetic ground");mat.diffuse_color=(.19,.15,.10,1)
    bpy.context.object.data.materials.append(mat)
    bpy.ops.object.camera_add(location=(3,-5,2.0))
    cam=bpy.context.object;cam.rotation_euler=(-cam.location).to_track_quat("-Z","Y").to_euler()
    cam.data.type="ORTHO";cam.data.ortho_scale=3.3;s.camera=cam
    bpy.ops.object.light_add(type="AREA",location=(-3,-4,5))
    light=bpy.context.object;light.data.energy=650;light.data.shape="DISK";light.data.size=4
    light.rotation_euler=(-light.location).to_track_quat("-Z","Y").to_euler()
    transform=cam.matrix_world.copy()
    images=[]
    for i,frame in enumerate((21,61)):
        s.frame_set(frame)
        assert cam.matrix_world==transform
        path=folder/f"synthetic_{i}.png"
        s.render.filepath=str(path);bpy.ops.render.render(write_still=True)
        assert 0<path.stat().st_size<20*1024*1024
        image=bpy.data.images.load(str(path),check_existing=False)
        assert tuple(image.size)==(160,120)
        images.append(list(image.pixels))
    # Actual decoded pixel differences; static camera and light. Geometry test above isolates exact motion.
    rgb_diff=sum(abs(images[0][k]-images[1][k]) for k in range(len(images[0])) if k%4!=3)/(160*120*3)
    assert rgb_diff>.001, rgb_diff
    print("Synthetic render motion pixel difference:",rgb_diff)

if __name__=="__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(GrassTests))
    if not result.wasSuccessful():raise SystemExit(1)
    if os.environ.get("GRASS_TEST_RENDER_DIR"):render_pair(Path(os.environ["GRASS_TEST_RENDER_DIR"]))
