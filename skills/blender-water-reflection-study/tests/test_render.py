import sys,tempfile,unittest
sys.dont_write_bytecode = True
from pathlib import Path
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import water_reflection as w
class RenderTests(unittest.TestCase):
    def test_actual_roughness_comparison(self):
        startup=bpy.context.scene
        with tempfile.TemporaryDirectory(prefix="synthetic-reflection-test-") as t:
            root=Path(t)/"new"
            report=w.main(["--create-blank-study","--render-demo","--output-dir",str(root)])
            self.assertEqual(bpy.context.scene,startup)
            paths=[root/f"{v}.png" for v in report["rendered_variants"]]
            self.assertEqual(set(paths),set(root.iterdir()))
            self.assertLess(sum(p.stat().st_size for p in paths),20*1024*1024)
            images=[bpy.data.images.load(str(p),check_existing=False) for p in paths]
            try:
                self.assertEqual(tuple(images[0].size),(160,160))
                self.assertEqual(tuple(images[1].size),(160,160))
                a,b=[list(im.pixels) for im in images]
                self.assertGreater(max(abs(x-y) for x,y in zip(a,b)),.05)
            finally:
                for im in images:bpy.data.images.remove(im)
if __name__=="__main__":
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(RenderTests))
    if not result.wasSuccessful():raise RuntimeError("reflection export test failed")
