import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

from PIL import Image, PngImagePlugin
import review as r

PAIRS = [[[1,y],[2,y]] for y in range(5)]


def doc(pairs=PAIRS,name="frame.png",ratio=2,distance=2):
    return json.dumps({"image":name,"pairs":pairs,"max_distance_px":distance,"min_ratio":ratio}).encode()


class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=pathlib.Path(self.tmp.name)
        im=Image.new("RGB",(4,5),(0,0,0))
        for y in range(5):
            im.putpixel((2,y),(255,255,255))
        im.save(self.root/"frame.png")

    def tearDown(self):
        self.tmp.cleanup()

    def test_actual_black_white(self):
        d=r.review(self.root,doc())
        self.assertAlmostEqual(d["minimum_ratio"],21)
        self.assertEqual(d["below_threshold_pairs"],0)
        self.assertFalse(d["visual_approval"])

    def test_actual_low_pair(self):
        im=Image.open(self.root/"frame.png")
        im.load()
        im.putpixel((2,0),(0,0,0))
        im.save(self.root/"frame.png")
        d=r.review(self.root,doc())
        self.assertEqual(d["status"],"REVIEW_LOW_SEPARATION")
        self.assertEqual(d["below_threshold_pairs"],1)
        self.assertAlmostEqual(d["minimum_ratio"],1)

    def test_missing_unknown(self):
        self.assertEqual(r.review(self.root,doc([None]+PAIRS[1:]))["status"],"UNKNOWN")

    def test_bad_coords_duplicate_and_distance(self):
        for bad in ([PAIRS[0]]*5,[[[1,0],[9,0]]]+PAIRS[1:],[[[0,0],[3,0]]]+PAIRS[1:]):
            with self.assertRaises(ValueError):
                r.review(self.root,doc(bad))

    def test_invalid_mode(self):
        Image.new("RGBA",(4,5)).save(self.root/"frame.png")
        with self.assertRaises(ValueError):
            r.review(self.root,doc())

    def test_invalid_color_metadata(self):
        png=PngImagePlugin.PngInfo()
        png.add(b"gAMA",(45455).to_bytes(4,"big"))
        Image.new("RGB",(4,5)).save(self.root/"frame.png",pnginfo=png)
        with self.assertRaises(ValueError):
            r.review(self.root,doc())

    def test_symlink_and_traversal(self):
        (self.root/"linked.png").symlink_to(self.root/"frame.png")
        with self.assertRaises(OSError):
            r.review(self.root,doc(name="linked.png"))
        with self.assertRaises(ValueError):
            r.review(self.root,doc(name="../frame.png"))

    def test_cli(self):
        d=subprocess.run([sys.executable,"-B",r.__file__,"--root",str(self.root)],input=doc(),capture_output=True)
        self.assertEqual(d.returncode,0)
        self.assertAlmostEqual(json.loads(d.stdout)["minimum_ratio"],21)
        d=subprocess.run([sys.executable,"-B",r.__file__,"--root",str(self.root)],input=doc([None]+PAIRS[1:]),capture_output=True)
        self.assertEqual(d.returncode,1)

if __name__=="__main__":
    unittest.main()
