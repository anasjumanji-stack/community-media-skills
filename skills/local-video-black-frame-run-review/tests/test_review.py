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

ARGS=0,1.5,.5,16,.98
@unittest.skipIf(Image is None,"Pillow unavailable")
class Stats(unittest.TestCase):
    def test_black(self):
        self.assertTrue(r.measure(Image.new("RGB",(20,20),"black"),16,.98)["candidate"])
    def test_white(self):
        self.assertFalse(r.measure(Image.new("RGB",(20,20),"white"),16,.98)["candidate"])
    def test_border_not_whole(self):
        img=Image.new("RGB",(20,20),"black");img.paste("white",(2,2,18,18))
        self.assertFalse(r.measure(img,16,.98)["candidate"])
    def test_png_cutoff_inclusive(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)/"fixture.png";Image.new("RGB",(20,20),(16,16,16)).save(p)
            with Image.open(p) as f:self.assertEqual(r.measure(f,16,1)["near_black_fraction"],1)
    def test_runs_failure_break(self):
        rows=[{"status":status,"candidate":c,"requested_seconds":i*.5} for i,(status,c) in enumerate([("measured",True),("failed",True),("measured",True),("measured",True),("measured",False)])]
        self.assertEqual([x["consecutive_candidate_samples"] for x in r.runs(rows)],[1,2])
        self.assertEqual(r.runs(rows)[1]["sample_span_seconds"],.5)
class InputTests(unittest.TestCase):
    def test_grid(self):
        self.assertEqual(r.sample_times(0,1,.3,16,.98),[0,.3,.6,.9])
        for args in [(0,1,.01,16,.98),(0,10,.1,16,.98),(0,0,.5,16,.98)]:
            with self.assertRaises(r.ReviewError):r.sample_times(*args)
    def test_missing(self):
        with patch.object(r.shutil,"which",return_value=None):
            self.assertEqual(r.review(".","x.mp4",*ARGS)[1]["status"],"unavailable")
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
            code,result=r.review(tmp,"fixture.mp4",*ARGS)
            self.assertEqual(code,1,result);self.assertEqual(result["candidate_sample_runs"][0]["consecutive_candidate_samples"],2)
            self.assertEqual(result["candidate_sample_runs"][0]["sample_span_seconds"],.5)
            self.assertEqual(r.review(tmp,"fixture.mp4",0,2,.5,16,.98)[0],2)
