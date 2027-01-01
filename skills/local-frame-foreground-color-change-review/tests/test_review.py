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

ARGS=[0,0,.5,1],.1,.2
@unittest.skipIf(Image is None,"Pillow unavailable")
class Stats(unittest.TestCase):
    def test_equivalent_chroma(self):
        d=r.compare(Image.new("RGB",(20,20),(100,50,0)),Image.new("RGB",(20,20),(200,100,0)),*ARGS)
        self.assertAlmostEqual(d["chromaticity_total_variation"],0)
        self.assertGreater(d["absolute_luminance_delta"],0)
    def test_color_change(self):
        d=r.compare(Image.new("RGB",(20,20),"red"),Image.new("RGB",(20,20),"blue"),*ARGS)
        self.assertEqual(d["chromaticity_total_variation"],1);self.assertTrue(d["flags"])
    def test_zero_undefined(self):
        d=r.compare(Image.new("RGB",(20,20),"black"),Image.new("RGB",(20,20),"black"),*ARGS)
        self.assertIsNone(d["chromaticity_total_variation"]);self.assertTrue(d["flags"])
    def test_outside_roi(self):
        a=Image.new("RGB",(20,20),"red");b=a.copy();b.paste("white",(10,0,20,20))
        self.assertFalse(r.compare(a,b,*ARGS)["flags"])
    def test_png(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)/"fixture.png";Image.new("RGB",(20,20),"red").save(p)
            with Image.open(p) as f:self.assertEqual(r.compare(f,f,*ARGS)["chromaticity_total_variation"],0)
class InputTests(unittest.TestCase):
    def test_invalid(self):
        self.assertEqual(r.review(".","x.mp4",[[0,.3]],[0,0,2,1],.1,.2)[0],2)
        self.assertEqual(r.review(".","x.mp4",[[0,.3],[0,.3]],*ARGS)[0],2)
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
            subprocess.run(["ffmpeg","-nostdin","-v","error","-f","lavfi","-i","color=red:s=64x64:r=10:d=2","-vf","drawbox=x=0:y=0:w=32:h=64:color=blue:t=fill:enable='gte(t,1)'","-pix_fmt","yuv420p","-c:v","libx264","-threads","1",str(p)],check=True,timeout=15)
            code,result=r.review(tmp,"fixture.mp4",[[.1,.5],[.5,1.5]],*ARGS)
            self.assertEqual(code,1,result)
            self.assertAlmostEqual(result["pairs"][0]["chromaticity_total_variation"],0)
            self.assertGreater(result["pairs"][1]["chromaticity_total_variation"],.95)
            self.assertEqual(r.review(tmp,"fixture.mp4",[[.5,2]],*ARGS)[0],2)
