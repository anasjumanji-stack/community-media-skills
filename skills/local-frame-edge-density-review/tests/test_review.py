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
    def test_uniform(self):
        d=r.screen(Image.new("RGB",(16,16),"white"),16,[0,0,1,1],.1,.8)
        self.assertEqual(d["edge_coverage"],0)
        self.assertTrue(d["flags"])
    def test_vertical_boundary(self):
        img=Image.new("RGB",(10,10),"white");img.paste("black",(0,0,5,10))
        d=r.screen(img,1,[0,0,1,1],0,1)
        self.assertEqual(d["tested_pixels"],81)
        self.assertEqual(d["edge_pixels"],9)
    def test_roi_excludes_boundary(self):
        img=Image.new("RGB",(10,10),"white");img.paste("black",(0,0,5,10))
        self.assertEqual(r.screen(img,1,[0,0,.5,1],0,1)["edge_pixels"],0)
    def test_tiny_roi(self):
        with self.assertRaises(r.ReviewError):r.screen(Image.new("RGB",(16,16)),1,[0,0,.05,.05],0,1)
    def test_png_checker(self):
        with tempfile.TemporaryDirectory() as tmp:
            img=Image.new("RGB",(20,20)); img.putdata([((x+y)%2*255,)*3 for y in range(20) for x in range(20)])
            p=pathlib.Path(tmp)/"fixture.png";img.save(p)
            with Image.open(p) as f:self.assertEqual(r.screen(f,255,[0,0,1,1],0,1)["edge_coverage"],1)

class InputTests(unittest.TestCase):
    def test_invalid(self):
        self.assertEqual(r.review(".","a.mp4",[0],0,[0,0,1,1],.1,.8)[0],2)
        self.assertEqual(r.review(".","a.mp4",[0,0],16,[0,0,1,1],.1,.8)[0],2)
    def test_unavailable(self):
        with patch.object(r.shutil,"which",return_value=None):
            self.assertEqual(r.review(".","a.mp4",[0],16,[0,0,1,1],.1,.8)[1]["status"],"unavailable")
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
            code,result=r.review(tmp,"fixture.mp4",[.1,1],16,[0,0,1,1],.1,.8)
            self.assertEqual(code,1,result)
            for f in result["frames"]:
                self.assertEqual(f["edge_coverage"],0)
            self.assertEqual(r.review(tmp,"fixture.mp4",[2],16,[0,0,1,1],.1,.8)[0],2)
