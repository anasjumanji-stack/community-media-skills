import sys,tempfile,unittest
sys.dont_write_bytecode = True
from pathlib import Path
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import soil_crack as s
class RenderTests(unittest.TestCase):
    def test_actual_open_gap_render(self):
        startup=bpy.context.scene
        with tempfile.TemporaryDirectory(prefix="synthetic-soil-test-") as t:
            root=Path(t)/"new"
            report=s.main(["--create-blank-study","--render-demo","--output-dir",str(root)])
            self.assertEqual(bpy.context.scene,startup)
            paths=[root/f"frame-{n:03d}.png" for n in report["rendered_frames"]]
            self.assertEqual(set(paths),set(root.iterdir()))
            self.assertLess(sum(x.stat().st_size for x in paths),20*1024*1024)
            images=[bpy.data.images.load(str(p),check_existing=False) for p in paths]
            try:
                self.assertEqual(tuple(images[0].size),(128,128))
                self.assertEqual(tuple(images[1].size),(128,128))
                a,b=[list(im.pixels) for im in images]
                self.assertGreater(max(abs(x-y) for x,y in zip(a,b)),.05)
            finally:
                for im in images:bpy.data.images.remove(im)
if __name__=="__main__":
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(RenderTests))
    if not result.wasSuccessful():raise RuntimeError("soil render test failed")
