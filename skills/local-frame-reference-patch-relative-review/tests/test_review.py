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

ARGS=[[0,0],[.2,.2]],[0,0,.5,1],20
@unittest.skipIf(Image is None,"Pillow unavailable")
class Stats(unittest.TestCase):
    def test_same(self):
        a=Image.new("RGB",(20,20),"red");d=r.compare(a,a,[0,0,.5,1],0)
        self.assertFalse(d["flags"]);self.assertEqual(d["mean_rgb_euclidean_distance"],0)
    def test_delta(self):
        a=Image.new("RGB",(20,20),(100,50,30));b=Image.new("RGB",(20,20),(103,54,30))
        d=r.compare(a,b,[0,0,1,1],4)
        self.assertEqual(d["signed_candidate_minus_reference_rgb"],[3,4,0]);self.assertEqual(d["mean_rgb_euclidean_distance"],5)
        self.assertTrue(d["flags"])
    def test_different_dimensions(self):
        a=Image.new("RGB",(20,20),"red");b=Image.new("RGB",(40,40),"red")
        d=r.compare(a,b,[0,0,.5,1],0)
        self.assertEqual(d["reference"]["pixels"],200);self.assertEqual(d["candidate"]["pixels"],800)
        self.assertFalse(d["flags"])
    def test_outside_roi(self):
        a=Image.new("RGB",(20,20),"white");b=a.copy();b.paste("black",(10,0,20,20))
        self.assertFalse(r.compare(a,b,[0,0,.5,1],0)["flags"])
    def test_png_threshold(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)/"fixture.png";Image.new("RGB",(20,20),(105,100,100)).save(p)
            with Image.open(p) as f:self.assertFalse(r.compare(Image.new("RGB",(20,20),(100,100,100)),f,[0,0,1,1],5)["flags"])
class InputTests(unittest.TestCase):
    def test_invalid(self):
        self.assertEqual(r.review(".","x.mp4","y.mp4",[[0,0]],[0,0,2,1],20)[0],2)
        self.assertEqual(r.review(".","x.mp4","y.mp4",[[0,0],[0,0]],[0,0,1,1],20)[0],2)
    def test_missing(self):
        with patch.object(r.shutil,"which",return_value=None):
            self.assertEqual(r.review(".","x.mp4","y.mp4",*ARGS)[1]["status"],"unavailable")
    def test_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp);(p/"x.mp4").write_bytes(b"x");(p/"link.mp4").symlink_to("x.mp4")
            for f in ["../x.mp4","link.mp4"]:
                with self.assertRaises(r.ReviewError):r.open_video(tmp,f)
@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe") and Image,"local tools unavailable")
class ActualTests(unittest.TestCase):
    def test_mp4(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name,color in [("a","red"),("b","blue")]:
                p=pathlib.Path(tmp)/(name+".mp4")
                subprocess.run(["ffmpeg","-nostdin","-v","error","-f","lavfi","-i",f"color={color}:s=64x64:r=10:d=1","-pix_fmt","yuv420p","-c:v","libx264","-threads","1",str(p)],check=True,timeout=15)
            code,result=r.review(tmp,"a.mp4","b.mp4",*ARGS)
            self.assertEqual(code,1,result);self.assertGreater(result["pairs"][0]["mean_rgb_euclidean_distance"],300)
            self.assertEqual(r.review(tmp,"a.mp4","a.mp4",*ARGS)[1]["reason"],"reference_and_candidate_same_file")
