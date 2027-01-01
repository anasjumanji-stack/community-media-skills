"""Optional tiny actual-render smoke test; use isolated factory-startup Blender only."""
import sys
sys.dont_write_bytecode = True
import tempfile
import unittest
from pathlib import Path
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import ripple_study as r

class RenderTests(unittest.TestCase):
    def test_two_real_frames_change(self):
        startup=bpy.context.scene
        with tempfile.TemporaryDirectory(prefix="synthetic-ripple-test-") as t:
            root=Path(t)/"new"
            r.main(["--create-blank-study","--render-demo","--output-dir",str(root)])
            self.assertEqual(bpy.context.scene,startup)
            paths=[root/"frame-001.png",root/"frame-013.png"]
            self.assertEqual(set(root.iterdir()),set(paths))
            self.assertLess(sum(p.stat().st_size for p in paths),20*1024*1024)
            images=[bpy.data.images.load(str(p),check_existing=False) for p in paths]
            try:
                self.assertEqual(tuple(images[0].size),(128,128))
                self.assertEqual(tuple(images[1].size),(128,128))
                a,b=[list(im.pixels) for im in images]
                # Positive measured render difference demonstrates the export did not accidentally
                # use one static pose. The independent evaluated-mesh test verifies true motion.
                self.assertGreater(max(abs(x-y) for x,y in zip(a,b)),.05)
            finally:
                for im in images:bpy.data.images.remove(im)
if __name__=="__main__":
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(RenderTests))
    if not result.wasSuccessful():raise RuntimeError("ripple render smoke test failed")
