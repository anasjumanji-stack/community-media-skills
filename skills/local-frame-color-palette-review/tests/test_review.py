import importlib.util
import pathlib
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

spec=importlib.util.spec_from_file_location("review",pathlib.Path(__file__).parents[1]/"scripts/review.py")
r=importlib.util.module_from_spec(spec); spec.loader.exec_module(r)
try:
    from PIL import Image
except ImportError:
    Image=None

@unittest.skipIf(Image is None,"Pillow unavailable")
class Stats(unittest.TestCase):
    def test_match_unmatch(self):
        img=Image.new("RGB",(20,20),"red");img.paste("white",(0,0,10,20))
        d=r.screen(img,["#FF0000"],0,.4)
        self.assertEqual(d["matched_fraction"],.5)
        self.assertEqual(d["unmatched_fraction"],.5)
        self.assertFalse(d["flags"])
    def test_nearest(self):
        img=Image.new("RGB",(20,20),(11,0,0))
        d=r.screen(img,["#000000","#140000"],10,1)
        self.assertEqual(d["palette_proportions"][1]["fraction_of_all_samples"],1)
    def test_tie(self):
        d=r.screen(Image.new("RGB",(10,10),(10,0,0)),["#000000","#140000"],10,1)
        self.assertEqual(d["distance_ties_assigned_to_first_palette_color"],100)
        self.assertEqual(d["palette_proportions"][0]["pixels"],100)
    def test_distance_inclusive(self):
        self.assertEqual(r.screen(Image.new("RGB",(20,20),(4,3,0)),["#000000"],5,1)["matched_fraction"],1)
    def test_png_stride_bound(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)/"fixture.png";Image.new("RGB",(800,800),"white").save(p)
            with Image.open(p) as f:
                d=r.screen(f,["#FFFFFF"],0,1)
                self.assertLessEqual(d["sampled_pixels"],262144)
                self.assertEqual(d["matched_fraction"],1)

class InputTests(unittest.TestCase):
    def test_invalid(self):
        self.assertEqual(r.review(".","a.mp4",[0],["#000000","#000000"],10,.9)[0],2)
        self.assertEqual(r.review(".","a.mp4",[0,0],["#000000"],10,.9)[0],2)
    def test_unavailable(self):
        with patch.object(r.shutil,"which",return_value=None):
            self.assertEqual(r.review(".","a.mp4",[0],["#000000"],10,.9)[1]["status"],"unavailable")
    def test_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp);(p/"file.mp4").write_bytes(b"x");(p/"link.mp4").symlink_to("file.mp4")
            for f in ["../x.mp4","link.mp4"]:
                with self.assertRaises(r.ReviewError):r.open_video(tmp,f)

@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe") and Image,"local tools unavailable")
class ActualTests(unittest.TestCase):
    def test_mp4(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)/"fixture.mp4"
            subprocess.run(["ffmpeg","-nostdin","-v","error","-f","lavfi","-i","color=white:s=100x60:r=10:d=2","-pix_fmt","yuv420p","-c:v","libx264","-threads","1",str(p)],check=True,timeout=15)
            code,result=r.review(tmp,"fixture.mp4",[.1,1],["#000000"],10,.9)
            self.assertEqual(code,1,result)
            for f in result["frames"]:
                self.assertEqual(f["matched_fraction"],0)
            self.assertEqual(r.review(tmp,"fixture.mp4",[2],["#000000"],10,.9)[0],2)
