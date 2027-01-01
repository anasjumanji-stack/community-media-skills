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

ARGS="#FF0000",[0,0,.5,1],20,.8
@unittest.skipIf(Image is None,"Pillow unavailable")
class Stats(unittest.TestCase):
    def test_match(self):
        d=r.screen(Image.new("RGB",(20,20),"red"),*ARGS)
        self.assertEqual(d["matching_fraction"],1);self.assertFalse(d["flags"])
    def test_partial_roi(self):
        img=Image.new("RGB",(20,20),"red");img.paste("white",(0,0,5,20))
        d=r.screen(img,*ARGS)
        self.assertEqual(d["matching_fraction"],.5);self.assertTrue(d["flags"])
    def test_outside_roi(self):
        img=Image.new("RGB",(20,20),"red");img.paste("white",(10,0,20,20))
        self.assertFalse(r.screen(img,*ARGS)["flags"])
    def test_distance_inclusive(self):
        d=r.screen(Image.new("RGB",(20,20),(250,0,0)),"#FF0000",[0,0,1,1],5,1)
        self.assertEqual(d["matching_fraction"],1)
    def test_png(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)/"fixture.png";Image.new("RGB",(20,20),"white").save(p)
            with Image.open(p) as f:self.assertEqual(r.screen(f,*ARGS)["matching_fraction"],0)

class InputTests(unittest.TestCase):
    def test_invalid(self):
        self.assertEqual(r.review(".","x.mp4",[0],"red",[0,0,1,1],20,.8)[0],2)
        self.assertEqual(r.review(".","x.mp4",[0,0],*ARGS)[0],2)
    def test_missing(self):
        with patch.object(r.shutil,"which",return_value=None):
            self.assertEqual(r.review(".","x.mp4",[0],*ARGS)[1]["status"],"unavailable")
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
            subprocess.run(["ffmpeg","-nostdin","-v","error","-f","lavfi","-i","color=red:s=64x64:r=10:d=2","-vf","drawbox=x=0:y=0:w=32:h=64:color=white:t=fill:enable='gte(t,1)'","-pix_fmt","yuv420p","-c:v","libx264","-threads","1",str(p)],check=True,timeout=15)
            code,result=r.review(tmp,"fixture.mp4",[.1,1.5],*ARGS)
            self.assertEqual(code,1,result);self.assertGreater(result["frames"][0]["matching_fraction"],.99)
            self.assertEqual(result["frames"][1]["matching_fraction"],0)
            self.assertEqual(r.review(tmp,"fixture.mp4",[2],*ARGS)[0],2)
