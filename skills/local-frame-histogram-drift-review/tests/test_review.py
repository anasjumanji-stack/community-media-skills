import importlib.util
import pathlib
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

spec=importlib.util.spec_from_file_location("review",pathlib.Path(__file__).parents[1]/"scripts/review.py")
r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)
try:
    from PIL import Image
except ImportError:
    Image=None

@unittest.skipIf(Image is None,"Pillow unavailable")
class Stats(unittest.TestCase):
    def test_identical(self):
        h=r.histogram(Image.new("RGB",(20,20),"white"),32)
        self.assertEqual(r.compare(h,h,0)["total_variation_distance"],0)
    def test_disjoint(self):
        a=r.histogram(Image.new("RGB",(20,20),"black"),32)
        b=r.histogram(Image.new("RGB",(20,20),"white"),32)
        d=r.compare(a,b,.5)
        self.assertEqual(d["total_variation_distance"],1)
        self.assertTrue(d["flags"])
    def test_same_mean_distinct_distribution(self):
        img=Image.new("RGB",(20,20),"white");img.paste("black",(0,0,10,20))
        a=r.histogram(img,32)
        b=r.histogram(Image.new("RGB",(20,20),(128,128,128)),32)
        self.assertEqual(r.compare(a,b,.5)["total_variation_distance"],1)
    def test_png_half_overlap(self):
        with tempfile.TemporaryDirectory() as tmp:
            img=Image.new("RGB",(20,20),"white");img.paste("black",(0,0,10,20))
            p=pathlib.Path(tmp)/"fixture.png";img.save(p)
            with Image.open(p) as f:a=r.histogram(f,8)
            b=r.histogram(Image.new("RGB",(20,20),"white"),8)
            d=r.compare(a,b,.5)
            self.assertEqual(d["total_variation_distance"],.5);self.assertFalse(d["flags"])
    def test_normalized(self):
        self.assertEqual(r.compare([1,1],[50,50],0)["total_variation_distance"],0)

class InputTests(unittest.TestCase):
    def test_invalid(self):
        for pairs,bins in [([[1,0]],32),([[0,1],[0,1]],32),([[0,1]],31)]:
            self.assertEqual(r.review(".","x.mp4",pairs,bins,.5)[0],2)
    def test_missing(self):
        with patch.object(r.shutil,"which",return_value=None):
            self.assertEqual(r.review(".","x.mp4",[[0,1]],32,.5)[1]["status"],"unavailable")
    def test_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp);(p/"x.mp4").write_bytes(b"x");(p/"link.mp4").symlink_to("x.mp4")
            for f in ["../x.mp4","link.mp4"]:
                with self.assertRaises(r.ReviewError):r.open_video(tmp,f)

@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe") and Image,"local tools unavailable")
class ActualTests(unittest.TestCase):
    def test_mp4(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)/"fixture.mp4"
            subprocess.run(["ffmpeg","-nostdin","-v","error","-f","lavfi","-i","color=white:s=64x64:r=10:d=2","-vf","drawbox=x=0:y=0:w=64:h=64:color=black:t=fill:enable='lt(t,1)'","-pix_fmt","yuv420p","-c:v","libx264","-threads","1",str(p)],check=True,timeout=15)
            code,result=r.review(tmp,"fixture.mp4",[[.1,.5],[.5,1.5]],32,.5)
            self.assertEqual(code,1,result)
            self.assertEqual(result["pairs"][0]["total_variation_distance"],0)
            self.assertEqual(result["pairs"][1]["total_variation_distance"],1)
            self.assertEqual(r.review(tmp,"fixture.mp4",[[0,2]],32,.5)[0],2)
