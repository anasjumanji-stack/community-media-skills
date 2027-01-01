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
A=[0,0,.5,1]; B=[.5,0,1,1]

@unittest.skipIf(Image is None,"Pillow unavailable")
class Stats(unittest.TestCase):
    def test_uniform(self):
        d=r.screen(Image.new("RGB",(20,20),"white"),A,B,0)
        self.assertFalse(d["flags"]);self.assertEqual(d["absolute_median_difference"],0)
    def test_split(self):
        img=Image.new("RGB",(20,20),"white");img.paste("black",(0,0,10,20))
        d=r.screen(img,A,B,100)
        self.assertEqual(d["signed_median_a_minus_b"],-255)
        self.assertTrue(d["flags"]);self.assertEqual(d["region_a"]["pixels"],200)
    def test_even_median(self):
        img=Image.new("RGB",(10,10),"black");img.paste("white",(0,0,5,5))
        d=r.screen(img,A,B,127.5)
        self.assertEqual(d["region_a"]["median_luminance"],127.5)
        self.assertFalse(d["flags"])
    def test_tiny(self):
        with self.assertRaises(r.ReviewError):r.screen(Image.new("RGB",(10,10)),[0,0,.01,1],B,20)
    def test_png(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)/"frame.png";img=Image.new("RGB",(20,20),"black");img.paste("white",(0,10,20,20));img.save(p)
            with Image.open(p) as f:
                d=r.screen(f,[0,0,1,.5],[0,.5,1,1],20)
                self.assertEqual(d["absolute_median_difference"],255)

class InputTests(unittest.TestCase):
    def test_invalid(self):
        self.assertEqual(r.review(".","x.mp4",[0],A,A,50)[0],2)
        self.assertEqual(r.review(".","x.mp4",[0],A,B,256)[0],2)
        self.assertEqual(r.review(".","x.mp4",[0,0],A,B,50)[0],2)
    def test_missing(self):
        with patch.object(r.shutil,"which",return_value=None):
            self.assertEqual(r.review(".","x.mp4",[0],A,B,50)[1]["status"],"unavailable")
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
            subprocess.run(["ffmpeg","-nostdin","-v","error","-f","lavfi","-i","color=white:s=100x60:r=10:d=2","-vf","drawbox=x=0:y=0:w=50:h=60:color=black:t=fill","-pix_fmt","yuv420p","-c:v","libx264","-threads","1",str(p)],check=True,timeout=15)
            code,result=r.review(tmp,"fixture.mp4",[.1,1],A,B,100)
            self.assertEqual(code,1,result)
            for f in result["frames"]:self.assertGreater(f["absolute_median_difference"],240)
            self.assertEqual(r.review(tmp,"fixture.mp4",[2],A,B,100)[0],2)
