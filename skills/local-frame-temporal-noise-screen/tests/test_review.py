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

ARGS=[0,0,.5,1],5,.25,True
@unittest.skipIf(Image is None,"Pillow unavailable")
class Stats(unittest.TestCase):
    def test_equal(self):
        img=Image.new("RGB",(20,20),"white");d=r.compare(img,img,*ARGS)
        self.assertEqual(d["difference_fraction"],0);self.assertFalse(d["flags"])
    def test_bidirectional(self):
        a=Image.new("RGB",(20,20),(100,100,100));b=a.copy()
        b.paste((110,110,110),(0,0,5,20));b.paste((90,90,90),(5,0,10,20))
        d=r.compare(a,b,*ARGS)
        self.assertEqual(d["signed_mean_luminance_delta"],0);self.assertEqual(d["difference_fraction"],1)
        self.assertEqual(d["rms_luminance_difference"],10)
    def test_outside_roi(self):
        a=Image.new("RGB",(20,20),"white");b=a.copy();b.paste("black",(10,0,20,20))
        self.assertFalse(r.compare(a,b,*ARGS)["flags"])
    def test_static_required(self):
        a=Image.new("RGB",(20,20),"white")
        with self.assertRaises(r.ReviewError):r.compare(a,a,[0,0,1,1],5,.2,False)
    def test_png_delta_inclusive(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)/"fixture.png";Image.new("RGB",(20,20),(105,105,105)).save(p)
            with Image.open(p) as f:
                d=r.compare(Image.new("RGB",(20,20),(100,100,100)),f,*ARGS)
                self.assertEqual(d["difference_fraction"],1)
class InputTests(unittest.TestCase):
    def test_invalid(self):
        self.assertEqual(r.review(".","x.mp4",[[0,.3]],[0,0,1,1],5,.25,False)[0],2)
        self.assertEqual(r.review(".","x.mp4",[[0,.6]],*ARGS)[0],2)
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
            subprocess.run(["ffmpeg","-nostdin","-v","error","-f","lavfi","-i","color=white:s=64x64:r=10:d=2","-vf","drawbox=x=0:y=0:w=32:h=64:color=black:t=fill:enable='lt(t,1)'","-pix_fmt","yuv420p","-c:v","libx264","-threads","1",str(p)],check=True,timeout=15)
            code,result=r.review(tmp,"fixture.mp4",[[.2,.4],[.8,1.1]],*ARGS)
            self.assertEqual(code,1,result)
            self.assertEqual(result["pairs"][0]["difference_fraction"],0)
            self.assertEqual(result["pairs"][1]["difference_fraction"],1)
            self.assertEqual(r.review(tmp,"fixture.mp4",[[1.8,2]],*ARGS)[0],2)
