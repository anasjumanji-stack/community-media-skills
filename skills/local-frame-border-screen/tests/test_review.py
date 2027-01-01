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
    from PIL import Image,ImageDraw
except ImportError:
    Image=ImageDraw=None

@unittest.skipIf(Image is None,"Pillow unavailable")
class ScreenTests(unittest.TestCase):
    def test_light(self):
        self.assertFalse(r.screen(Image.new("L",(100,80),180),16,.95,.2)["flags"])
    def test_letterbox(self):
        img=Image.new("L",(100,80),180)
        d=ImageDraw.Draw(img); d.rectangle((0,0,99,7),fill=0); d.rectangle((0,72,99,79),fill=0)
        got=r.screen(img,16,.95,.2)
        self.assertEqual(got["edges"]["top"]["candidate_pixels"],8)
        self.assertEqual(got["edges"]["bottom"]["candidate_pixels"],8)
        self.assertTrue(got["edges"]["top"]["visible_transition_at_candidate_end"])
        self.assertEqual(got["edges"]["left"]["candidate_pixels"],0)
    def test_pillarbox(self):
        img=Image.new("L",(100,80),150)
        d=ImageDraw.Draw(img); d.rectangle((0,0,9,79),fill=2); d.rectangle((92,0,99,79),fill=16)
        got=r.screen(img,16,.95,.2)["edges"]
        self.assertEqual((got["left"]["candidate_pixels"],got["right"]["candidate_pixels"]),(10,8))
    def test_dark_art_cap(self):
        got=r.screen(Image.new("L",(100,80),8),16,.95,.1)
        self.assertTrue(got["whole_frame_near_black"])
        self.assertEqual(got["edges"]["left"]["candidate_pixels"],10)
        self.assertTrue(got["edges"]["left"]["cap_reached"])
        self.assertFalse(got["edges"]["left"]["visible_transition_at_candidate_end"])
    def test_interior_not_border(self):
        img=Image.new("L",(100,80),180); ImageDraw.Draw(img).rectangle((10,10,89,69),fill=0)
        self.assertFalse(r.screen(img,16,.95,.2)["flags"])
    def test_fraction(self):
        img=Image.new("L",(100,80),180); ImageDraw.Draw(img).rectangle((0,0,89,0),fill=0)
        self.assertEqual(r.screen(img,16,.95,.2)["edges"]["top"]["candidate_pixels"],0)
        self.assertEqual(r.screen(img,16,.9,.2)["edges"]["top"]["candidate_pixels"],1)
    def test_bad_geometry(self):
        with self.assertRaises(r.ReviewError): r.screen(Image.new("L",(10,10)),16,.95,.2)

class InputTests(unittest.TestCase):
    def test_bad_values(self):
        for args in [([0,0],16,.95,.2),([float("nan")],16,.95,.2),([0],65,.95,.2),([0],16,.79,.2),([0],16,.95,.3)]:
            self.assertEqual(r.review(".","x.mp4",*args)[0],2)
    def test_missing_tool(self):
        with patch.object(r.shutil,"which",return_value=None):
            self.assertEqual(r.review(".","x.mp4",[0],16,.95,.2)[1]["status"],"unavailable")
    def test_path_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(r.ReviewError): r.open_video(tmp,"../x.mp4")
    def test_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp); (p/"file.mp4").write_bytes(b"x"); (p/"link.mp4").symlink_to("file.mp4")
            with self.assertRaises(r.ReviewError): r.open_video(tmp,"link.mp4")

@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe") and Image,"local tools unavailable")
class ActualTests(unittest.TestCase):
    def test_video(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=pathlib.Path(tmp)/"bars.mp4"
            subprocess.run(["ffmpeg","-nostdin","-v","error","-f","lavfi","-i","color=white:s=100x60:r=10:d=2",
                            "-vf","pad=100:80:0:10:black","-pix_fmt","yuv420p","-c:v","libx264","-threads","1",str(path)],check=True,timeout=15)
            code,result=r.review(tmp,"bars.mp4",[.1,1],16,.95,.2)
            self.assertEqual(code,1,result)
            for f in result["frames"]:
                self.assertEqual(f["edges"]["top"]["candidate_pixels"],10)
                self.assertEqual(f["edges"]["bottom"]["candidate_pixels"],10)
            self.assertEqual(r.review(tmp,"bars.mp4",[2],16,.95,.2)[0],2)
