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
        d=r.screen(Image.new("RGB",(16,16),(120,120,120)),8,247,80,.1)
        self.assertEqual((d["p05"],d["p50"],d["p95"]), (120,120,120))
        self.assertEqual(d["flags"],["percentile_span_below_min"])
    def test_black_and_white(self):
        img=Image.new("RGB",(20,20),"white"); img.paste("black",(0,0,10,20))
        got=r.screen(img,0,255,120,.4)
        self.assertEqual(got["p95_minus_p05"],255)
        self.assertEqual((got["shadow_fraction"],got["highlight_fraction"]),(.5,.5))
        self.assertEqual(len(got["flags"]),2)
    def test_exact_threshold_no_false_flag(self):
        img=Image.new("RGB",(20,20),"white"); img.paste("black",(0,0,10,20))
        self.assertFalse(r.screen(img,0,255,255,.5)["flags"])
    def test_png_actual(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)/"fixture.png"; Image.new("RGB",(20,20),(8,8,8)).save(p)
            with Image.open(p) as f:
                self.assertEqual(r.screen(f,8,247,0,.99)["shadow_fraction"],1)

class InputTests(unittest.TestCase):
    def test_invalid(self):
        self.assertEqual(r.review(".","a.mp4",[0],8,7,80,.2)[0],2)
        self.assertEqual(r.review(".","a.mp4",[0,0],8,247,80,.2)[0],2)
    def test_unavailable(self):
        with patch.object(r.shutil,"which",return_value=None):
            self.assertEqual(r.review(".","a.mp4",[0],8,247,80,.2)[1]["status"],"unavailable")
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
            subprocess.run(["ffmpeg","-nostdin","-v","error","-f","lavfi","-i","color=white:s=100x60:r=10:d=2",
                            "-pix_fmt","yuv420p","-c:v","libx264","-threads","1",str(path)],check=True,timeout=15)
            code,result=r.review(tmp,"fixture.mp4",[.1,1],8,247,80,.2)
            self.assertEqual(code,1,result)
            for f in result["frames"]:
                self.assertGreater(f["highlight_fraction"],.99)
            self.assertEqual(r.review(tmp,"fixture.mp4",[2],8,247,80,.2)[0],2)
