import sys,tempfile,unittest,math
from pathlib import Path
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
import build_roots as r
P=dict(frames=49,scale=1,radius=.045,authorized=True)
CLI=["--create-blank-test-scene","--frames","49","--scale","1","--radius",".045"]
class Tests(unittest.TestCase):
    def tearDown(self):
        s=bpy.data.scenes.get(r.SCENE_NAME)
        if s:
            if bpy.context.window.scene==s:bpy.context.window.scene=next(x for x in bpy.data.scenes if x!=s)
            bpy.data.scenes.remove(s)
    def create(self,**kw):return r.build(**{**P,**kw})
    def graph(self,s,f):
        bpy.context.window.scene=s;s.frame_set(f);bpy.context.view_layer.update();return bpy.context.evaluated_depsgraph_get()
    def connected(self,mesh):
        adj=[[] for _ in mesh.vertices]
        for e in mesh.edges:
            a,b=e.vertices;adj[a].append(b);adj[b].append(a)
        seen={0};todo=[0]
        while todo:
            i=todo.pop()
            for j in adj[i]:
                if j not in seen:seen.add(j);todo.append(j)
        return len(seen)==len(mesh.vertices)
    def test_actual_evaluated_junction_graph_and_growth_every_frame(self):
        s,root,skin,back=self.create();skin.show_viewport=False;old=None;err=0
        try:
            for f in range(1,50):
                dg=self.graph(s,f);e=root.evaluated_get(dg);me=e.to_mesh()
                try:
                    self.assertEqual(len(me.vertices),len(r.BRANCHES)+1)
                    self.assertEqual({tuple(sorted(edge.vertices)) for edge in me.edges},{tuple(sorted(edge)) for edge in r.EDGES})
                    self.assertTrue(self.connected(me))
                    xyz=[e.matrix_world @ v.co for v in me.vertices];expected=r.positions((f-1)/48,1)
                    self.assertLess(xyz[0].length,1e-6)
                    for a,b in zip(xyz,expected):err=max(err,(a-b).length);self.assertLess((a-b).length,1e-5)
                    lengths=[(xyz[a]-xyz[b]).length for a,b in r.EDGES]
                    if old is not None:self.assertTrue(all(b>=a-2e-6 for a,b in zip(old,lengths)))
                    old=lengths
                finally:e.to_mesh_clear()
            self.assertAlmostEqual(sum(old),sum(math.sqrt(sum(v*v for v in off)) for p,off,start,end,taper in r.BRANCHES),places=5)
            print("Actual centerline maximum geometry error",err,"final total graph length",sum(old))
        finally:skin.show_viewport=True
    def test_staggered_branch_timing(self):
        early=r.positions(.15,1);later=r.positions(.55,1);last=r.positions(1,1)
        def lengths(x):return [(x[a]-x[b]).length for a,b in r.EDGES]
        le,ll,lf=map(lengths,(early,later,last))
        self.assertGreater(le[0],.20);self.assertLess(le[5],lf[5]*.10)
        self.assertGreater(ll[5],le[5]);self.assertLess(ll[9],lf[9]*.10)
    def test_renderable_skin_connected_final(self):
        s,root,skin,back=self.create();dg=self.graph(s,49);e=root.evaluated_get(dg);me=e.to_mesh()
        try:
            self.assertGreater(len(me.polygons),20);self.assertTrue(self.connected(me))
            print("Actual final skin mesh vertices/faces",len(me.vertices),len(me.polygons))
        finally:e.to_mesh_clear()
        self.assertTrue(skin.show_render);self.assertEqual(s.render.threads,2)
    def test_invalid_bounds_no_creation(self):
        for kw in ({"frames":23},{"scale":.6},{"radius":float("inf")},{"radius":.08},{"authorized":False}):
            with self.subTest(kw=kw),self.assertRaises(ValueError):self.create(**kw)
            self.assertIsNone(bpy.data.scenes.get(r.SCENE_NAME))
    def test_startup_and_collision(self):
        old=bpy.context.scene;before=[(o.name,tuple(o.location)) for o in old.objects]
        self.create();self.assertEqual(before,[(o.name,tuple(o.location)) for o in old.objects]);self.assertEqual(old,bpy.context.scene)
        with self.assertRaises(ValueError):self.create()
    def test_existing_directory_refused(self):
        with tempfile.TemporaryDirectory() as x:
            with self.assertRaises(ValueError):r.main(CLI+["--save-blend","--output-dir",x])
            self.assertIsNone(bpy.data.scenes.get(r.SCENE_NAME))
    def test_actual_fixed_camera_preview(self):
        s,root,skin,back=self.create();r.demo(s,1)
        with tempfile.TemporaryDirectory() as x:
            directory=Path(x);r.render_demo(s,directory);ims=[];data=[]
            try:
                for label in ("compact","middle","branched"):
                    im=bpy.data.images.load(str(directory/f"{label}.png"),check_existing=False);ims.append(im)
                    self.assertEqual(tuple(im.size),(96,96));data.append(list(im.pixels))
                diffs=[sum(abs(a-b) for i,(a,b) in enumerate(zip(x,y)) if i%4!=3)/(96*96*3) for x,y in zip(data,data[1:])]
                self.assertTrue(all(v>.001 for v in diffs));self.assertIsNone(s.camera.animation_data)
                self.assertLess(sum(p.stat().st_size for p in directory.iterdir()),20*1024*1024)
                print("Actual root growth RGB differences",diffs)
            finally:
                for im in ims:bpy.data.images.remove(im)
if __name__=="__main__":
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    if not result.wasSuccessful():raise RuntimeError("root tests failed")
