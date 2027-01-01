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

ARGS=8,0,0,2,8
@unittest.skipIf(Image is None,"Pillow unavailable")
class Stats(unittest.TestCase):
    def test_uniform(self):
        d=r.screen(Image.new("RGB",(32,32),"white"),*ARGS)
        self.assertFalse(d["flags"])
        self.assertTrue(d["axes"]["vertical"]["zero_interior_mean"])
    def test_tiles(self):
        img=Image.new("RGB",(32,32),"white")
        for y in range(0,32,8):
            for x in range(0,32,8):
                if (x//8+y//8)%2:img.paste("black",(x,y,x+8,y+8))
        got=r.screen(img,*ARGS)
        self.assertEqual(len(got["flags"]),2)
        self.assertEqual(got["axes"]["vertical"]["mean_boundary_difference"],255)
        self.assertEqual(got["axes"]["vertical"]["mean_interior_difference"],0)
    def test_phase_mismatch(self):
        img=Image.new("RGB",(32,32),"white")
        for x in range(0,32,16):img.paste("black",(x,0,x+8,32))
        self.assertTrue(r.screen(img,*ARGS)["axes"]["vertical"]["candidate"])
        self.assertFalse(r.screen(img,8,3,3,2,8)["flags"])
    def test_tiny(self):
        with self.assertRaises(r.ReviewError):r.screen(Image.new("RGB",(20,20)),*ARGS)
    def test_png_gradient(self):
        with tempfile.TemporaryDirectory() as tmp:
            img=Image.new("RGB",(32,32));img.putdata([(x*8,)*3 for y in range(32) for x in range(32)])
            p=pathlib.Path(tmp)/"fixture.png";img.save(p)
            with Image.open(p) as f:
                self.assertFalse(r.screen(f,*ARGS)["flags"])

class InputTests(unittest.TestCase):
    def test_invalid(self):
        self.assertEqual(r.review(".","x.mp4",[0],3,0,0,2,8)[0],2)
        self.assertEqual(r.review(".","x.mp4",[0],8,8,0,2,8)[0],2)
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
            subprocess.run(["ffmpeg","-nostdin","-v","error","-f","lavfi","-i","color=white:s=64x64:r=10:d=2","-vf","drawbox=x=0:y=0:w=32:h=64:color=black:t=fill","-pix_fmt","yuv420p","-c:v","libx264","-threads","1",str(p)],check=True,timeout=15)
            code,result=r.review(tmp,"fixture.mp4",[.1,1],*ARGS)
            self.assertEqual(code,1,result)
            for f in result["frames"]: self.assertTrue(f["axes"]["vertical"]["candidate"])
            self.assertEqual(r.review(tmp,"fixture.mp4",[2],*ARGS)[0],2)
