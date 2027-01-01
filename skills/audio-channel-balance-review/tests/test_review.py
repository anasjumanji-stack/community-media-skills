import importlib.util
import math
import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import wave
SCRIPTS=Path(__file__).resolve().parents[1]/"scripts"
sys.path.insert(0,str(SCRIPTS))
spec=importlib.util.spec_from_file_location("balance_review_local",SCRIPTS/"review.py")
r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)

def wav(path,channel_frames,width=2,rate=8000):
    frames=list(channel_frames);channels=len(frames[0])
    with wave.open(str(path),"wb") as w:
        w.setnchannels(channels);w.setsampwidth(width);w.setframerate(rate)
        raw=b"".join((bytes([v+128]) if width==1 else int(v).to_bytes(width,"little",signed=True)) for f in frames for v in f)
        w.writeframes(raw)

class BalanceTests(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.path=self.root/"test.wav"
    def tearDown(self):self.tmp.cleanup()
    def run_review(self,rm=3,pk=3,floor=-60,win=250):return r.review(self.root,"test.wav",win,rm,pk,floor)
    def test_known_spread_and_last_partial_window(self):
        wav(self.path,[(8000,4000)]*2000+[(4000,4000)]*321)
        code,d=self.run_review()
        self.assertEqual(code,1);self.assertEqual(d["total_windows"],2);self.assertEqual(d["flagged_windows"],1)
        self.assertAlmostEqual(d["windows"][0]["rms_balance"]["spread_db"],20*math.log10(2),places=5)
        self.assertAlmostEqual(d["windows"][0]["peak_balance"]["spread_db"],20*math.log10(2),places=5)
        self.assertEqual(d["windows"][1]["frames"],321)
    def test_balanced_and_threshold_strict(self):
        wav(self.path,[(1000,-1000)]*2000)
        code,d=self.run_review();self.assertEqual(code,0);self.assertEqual(d["flagged_windows"],0)
        self.assertEqual(d["windows"][0]["rms_balance"]["spread_db"],0)
    def test_active_silent_channel_unbounded(self):
        wav(self.path,[(9000,0)]*2000)
        code,d=self.run_review();self.assertEqual(code,1)
        self.assertIsNone(d["windows"][0]["rms_balance"]["spread_db"])
        self.assertTrue(d["windows"][0]["rms_balance"]["unbounded_due_to_zero"])
    def test_inactive_does_not_flag_silence(self):
        wav(self.path,[(1,0)]*2000)
        code,d=self.run_review();self.assertEqual(code,1)
        self.assertEqual(d["active_windows"],0);self.assertEqual(d["flagged_windows"],0)
        self.assertEqual(d["reason"],"all_windows_below_activity_floor")
    def test_pcm_widths(self):
        for width in [1,2,3,4]:
            with self.subTest(width=width):
                fs=1<<(width*8-1);wav(self.path,[(fs//4,-fs//4)]*2000,width)
                code,d=self.run_review();self.assertEqual(code,0)
                self.assertAlmostEqual(d["windows"][0]["channels"][0]["rms_fs"],.25)
    def test_invalid_input_and_paths(self):
        wav(self.path,[(1000,)]*2000)
        with self.assertRaises(r.ReviewError):self.run_review()
        wav(self.path,[(1000,1000)]*2000)
        for args in [(0,3,-60,250),(3,3,-101,250),(3,3,-60,100),(float("nan"),3,-60,250)]:
            with self.subTest(args=args),self.assertRaises(r.ReviewError):self.run_review(*args)
        (self.root/"link.wav").symlink_to(self.path)
        for p in ("link.wav","../test.wav","/tmp/test.wav"):
            with self.subTest(p=p),self.assertRaises(r.ReviewError):r.review(self.root,p,250,3,3,-60)
        raw=self.path.read_bytes();self.path.write_bytes(raw[:-4])
        with self.assertRaises(r.ReviewError):self.run_review()

if __name__=="__main__":unittest.main()
