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
    def test_gray(self):
        d=r.screen(Image.new("RGB",(16,16),(120,120,120)),220,.3)
        self.assertEqual((d["p05"],d["p50"],d["p95"]), (0,0,0))
        self.assertFalse(d["flags"])
    def test_red(self):
        d=r.screen(Image.new("RGB",(16,16),(255,0,0)),220,.3)
        self.assertEqual(d["p95"],255)
        self.assertEqual(d["fraction_strictly_above_threshold"],1)
        self.assertTrue(d["flags"])
    def test_strict_threshold(self):
        img=Image.new("RGB",(20,20),"red")
        self.assertEqual(r.screen(img,255,0)["fraction_strictly_above_threshold"],0)
    def test_png_actual(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)/"fixture.png"; Image.new("RGB",(20,20),(20,10,10)).save(p)
            with Image.open(p) as f:
                self.assertEqual(r.screen(f,120,.99)["p50"],128)
    def test_black(self):
        self.assertEqual(r.screen(Image.new("RGB",(20,20),"black"),120,.1)["p50"],0)

class InputTests(unittest.TestCase):
    def test_invalid(self):
        self.assertEqual(r.review(".","a.mp4",[0],256,.3)[0],2)
        self.assertEqual(r.review(".","a.mp4",[0,0],220,.3)[0],2)
    def test_unavailable(self):
        with patch.object(r.shutil,"which",return_value=None):
            self.assertEqual(r.review(".","a.mp4",[0],220,.3)[1]["status"],"unavailable")
    def test_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp); (p/"file.mp4").write_bytes(b"x"); (p/"link.mp4").symlink_to("file.mp4")
            for f in ["../x.mp4","link.mp4"]:
                with self.assertRaises(r.ReviewError): r.open_video(tmp,f)

@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe") and Image,"local tools unavailable")
class ActualTests(unittest.TestCase):
    def test_mp4(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=pathlib.Path(tmp)/"fixture.mp4"
            subprocess.run(["ffmpeg","-nostdin","-v","error","-f","lavfi","-i","color=red:s=100x60:r=10:d=2",
                            "-pix_fmt","yuv420p","-c:v","libx264","-threads","1",str(path)],check=True,timeout=15)
            code,result=r.review(tmp,"fixture.mp4",[.1,1],220,.3)
            self.assertEqual(code,1,result)
            for f in result["frames"]:
                self.assertGreater(f["fraction_strictly_above_threshold"],.99)
            self.assertEqual(r.review(tmp,"fixture.mp4",[2],220,.3)[0],2)
