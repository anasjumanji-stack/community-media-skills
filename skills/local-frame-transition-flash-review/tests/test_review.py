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

ARGS=50,200,160,.25
@unittest.skipIf(Image is None,"Pillow unavailable")
class Stats(unittest.TestCase):
    def test_equal(self):
        img=Image.new("RGB",(20,20),"white")
        self.assertEqual(r.compare(img,img,*ARGS)["either_crossing_fraction"],0)
    def test_brightening(self):
        d=r.compare(Image.new("RGB",(20,20),"black"),Image.new("RGB",(20,20),"white"),*ARGS)
        self.assertEqual(d["dark_to_bright_fraction"],1);self.assertTrue(d["flags"])
    def test_same_average_opposite_crossings(self):
        a=Image.new("RGB",(20,20),"white");a.paste("black",(0,0,10,20))
        b=Image.new("RGB",(20,20),"black");b.paste("white",(0,0,10,20))
        d=r.compare(a,b,*ARGS)
        self.assertEqual((d["dark_to_bright_fraction"],d["bright_to_dark_fraction"]),(.5,.5))
        self.assertEqual(d["either_crossing_fraction"],1)
    def test_threshold_exact(self):
        a=Image.new("RGB",(20,20),(40,40,40));b=Image.new("RGB",(20,20),(200,200,200))
        self.assertEqual(r.compare(a,b,50,200,160,1)["either_crossing_fraction"],1)
        self.assertFalse(r.compare(a,b,50,200,160,1)["flags"])
    def test_png_no_delta(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)/"fixture.png";Image.new("RGB",(20,20),(200,200,200)).save(p)
            with Image.open(p) as f:
                self.assertEqual(r.compare(Image.new("RGB",(20,20),(50,50,50)),f,*ARGS)["either_crossing_fraction"],0)

class InputTests(unittest.TestCase):
    def test_invalid(self):
        for pairs in ([[0,1]],[[1,0]],[[0,.1],[0,.1]]):
            self.assertEqual(r.review(".","x.mp4",pairs,*ARGS)[0],2)
    def test_missing(self):
        with patch.object(r.shutil,"which",return_value=None):
            self.assertEqual(r.review(".","x.mp4",[[0,.2]],*ARGS)[1]["status"],"unavailable")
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
            code,result=r.review(tmp,"fixture.mp4",[[.2,.4],[.8,1.1]],*ARGS)
            self.assertEqual(code,1,result)
            self.assertEqual(result["pairs"][0]["either_crossing_fraction"],0)
            self.assertEqual(result["pairs"][1]["dark_to_bright_fraction"],1)
            self.assertEqual(r.review(tmp,"fixture.mp4",[[1.8,2]],*ARGS)[0],2)
