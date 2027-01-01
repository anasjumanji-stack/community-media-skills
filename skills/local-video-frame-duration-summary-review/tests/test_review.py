import importlib.util
from fractions import Fraction
import pathlib
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

spec=importlib.util.spec_from_file_location("review",pathlib.Path(__file__).parents[1]/"scripts/review.py")
r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)
def frames(pts):return [{"pts":x,"duration":None,"pkt_duration":None} for x in pts]
def meta(n):return {"time_base":"1/1000","declared_frame_count":n}
class Stats(unittest.TestCase):
    def test_distribution(self):
        code,d=r.summarize(frames([0,10,30,90,100]),meta(5),Fraction(10),5,3)
        self.assertEqual(code,0)
        self.assertEqual([x["count"] for x in d["histogram"]],[0,2,1,0,0,1])
        self.assertEqual(d["longest_observed_intervals"][0]["frame_index"],2)
        self.assertEqual(d["summary_ms"]["max"],60)
    def test_missing_no_bridge(self):
        code,d=r.summarize(frames([0,None,30,40]),meta(4),Fraction(10),5,3)
        self.assertEqual(code,1);self.assertEqual(d["measured_nonterminal_positive_intervals"],1)
    def test_duplicate_reverse(self):
        code,d=r.summarize(frames([0,10,10,5,20]),meta(5),Fraction(10),4,3)
        self.assertEqual(code,1);self.assertEqual(d["duplicate_pts_frames"],1);self.assertEqual(d["reverse_adjacent_intervals"],1)
    def test_terminal_separate(self):
        f=frames([0,20]);f[-1]["duration"]=500
        code,d=r.summarize(f,meta(2),Fraction(10),4,3)
        self.assertEqual(code,0);self.assertEqual(d["summary_ms"]["max"],20)
        self.assertEqual(d["terminal_frame"]["separate_decoded_duration_fields_ms"]["duration"],500)
        self.assertIsNone(d["terminal_frame"]["observed_pts_dwell_ms"])
    def test_one_frame(self):
        self.assertEqual(r.summarize(frames([0]),meta(1),Fraction(10),4,3)[0],1)
    def test_parse(self):
        got=r.parse_frames(b'{"frames":[{"pts":"12","duration":"3"},{"pts":"N/A"}]}')
        self.assertEqual(got[0]["pts"],12);self.assertIsNone(got[1]["pts"])
        with self.assertRaises(r.ReviewError):r.parse_frames(b'{"frames":[{"pts":true}]}')
class Inputs(unittest.TestCase):
    def test_invalid(self):
        self.assertEqual(r.review(".","x.mp4","0",10,5)[0],2)
        self.assertEqual(r.review(".","x.mp4","10",201,5)[0],2)
    def test_missing(self):
        with patch.object(r.shutil,"which",return_value=None):
            self.assertEqual(r.review(".","x.mp4","10",10,5)[1]["status"],"unavailable")
    def test_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp);(p/"x.mp4").write_bytes(b"x");(p/"link.mp4").symlink_to("x.mp4")
            for f in ["../x.mp4","link.mp4"]:
                with self.assertRaises(r.ReviewError):r.open_video(tmp,f)
@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"local tools unavailable")
class Actual(unittest.TestCase):
    def test_cfr_and_vfr(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)
            for name,filters in [("cfr",[]),("vfr",["-vf","select='not(eq(n,3))'","-fps_mode","vfr"])]:
                subprocess.run(["ffmpeg","-nostdin","-v","error","-f","lavfi","-i","color=white:s=64x64:r=10:d=1",*filters,"-c:v","libx264","-threads","1",str(p/(name+".mp4"))],check=True,timeout=15)
            c,d=r.review(tmp,"cfr.mp4","50",10,3)
            self.assertEqual(c,0,d);self.assertAlmostEqual(d["summary_ms"]["max"],100)
            c,d=r.review(tmp,"vfr.mp4","50",10,3)
            self.assertEqual(c,0,d);self.assertAlmostEqual(d["summary_ms"]["max"],200)
