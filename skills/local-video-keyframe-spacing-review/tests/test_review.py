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
M={"time_base":"1/1000"}
class Stats(unittest.TestCase):
    def test_gap(self):
        c,d=r.summarize([(0,"K_"),(20,"__"),(1000,"K_"),(3200,"K_")],M,Fraction(2))
        self.assertEqual(c,1);self.assertEqual(d["summary_gap_seconds"]["max"],2.2);self.assertEqual(d["gaps_above_max"],1)
    def test_exact_max(self):
        c,d=r.summarize([(0,"K"),(1000,"K")],M,Fraction(1))
        self.assertEqual(c,0);self.assertEqual(d["gaps_above_max"],0)
    def test_decode_order_sort(self):
        c,d=r.summarize([(1000,"K"),(20,"__"),(0,"K"),(2000,"K")],M,Fraction(1))
        self.assertEqual(c,0);self.assertEqual(d["summary_gap_seconds"]["max"],1)
    def test_missing(self):
        c,d=r.summarize([(0,"K"),(1000,None),(None,"K"),(2000,"K")],M,Fraction(3))
        self.assertEqual(c,1);self.assertEqual(d["key_packets_missing_pts"],1);self.assertEqual(d["packets_missing_flags"],1)
    def test_single_duplicate(self):
        self.assertEqual(r.summarize([(0,"K")],M,Fraction(1))[0],1)
        self.assertEqual(r.summarize([(0,"K"),(0,"K"),(1000,"K")],M,Fraction(1))[0],1)
    def test_parse(self):
        self.assertEqual(r.parse_packets(b'{"packets":[{"pts":"100","flags":"K_"},{"pts":"N/A"}]}'),[(100,"K_"),(None,None)])
        with self.assertRaises(r.ReviewError):r.parse_packets(b'{"packets":[{"pts":true}]}')
class Inputs(unittest.TestCase):
    def test_invalid(self):self.assertEqual(r.review(".","x.mp4","0")[0],2)
    def test_missing(self):
        with patch.object(r.shutil,"which",return_value=None):self.assertEqual(r.review(".","x.mp4","1")[1]["status"],"unavailable")
    def test_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp);(p/"x.mp4").write_bytes(b"x");(p/"link.mp4").symlink_to("x.mp4")
            for f in ["../x.mp4","link.mp4"]:
                with self.assertRaises(r.ReviewError):r.open_video(tmp,f)
@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"local tools unavailable")
class Actual(unittest.TestCase):
    def test_mp4(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)/"fixture.mp4"
            subprocess.run(["ffmpeg","-nostdin","-v","error","-f","lavfi","-i","color=white:s=64x64:r=10:d=3","-c:v","libx264","-g","10","-keyint_min","10","-sc_threshold","0","-threads","1",str(p)],check=True,timeout=15)
            c,d=r.review(tmp,"fixture.mp4","1")
            self.assertEqual(c,0,d);self.assertEqual(d["key_flagged_packet_count"],3);self.assertEqual(d["summary_gap_seconds"]["max"],1)
            self.assertEqual(r.review(tmp,"fixture.mp4","0.5")[0],1)
