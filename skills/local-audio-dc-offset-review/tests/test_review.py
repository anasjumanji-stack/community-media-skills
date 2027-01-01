import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest
import wave
SCRIPTS=Path(__file__).resolve().parents[1]/"scripts"
sys.path.insert(0,str(SCRIPTS))
spec=importlib.util.spec_from_file_location("dc_review_local",SCRIPTS/"review.py")
r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)

def wav(path,channel_frames,width=2,rate=8000):
    frames=list(channel_frames);ch=len(frames[0])
    with wave.open(str(path),"wb") as w:
        w.setnchannels(ch);w.setsampwidth(width);w.setframerate(rate)
        w.writeframes(b"".join((bytes([v+128]) if width==1 else int(v).to_bytes(width,"little",signed=True)) for f in frames for v in f))

class DCTests(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.path=self.root/"test.wav"
    def tearDown(self):self.tmp.cleanup()
    def run_review(self,dc=.01,rails=.01,win=250):return r.review(self.root,"test.wav",win,dc,rails)
    def test_local_bias_cancels_global(self):
        wav(self.path,[(2048,0)]*2000+[(-2048,0)]*2000)
        code,d=self.run_review();self.assertEqual(code,1)
        self.assertEqual(d["flagged_windows"],2);self.assertFalse(d["aggregate_flag"])
        self.assertEqual(d["channels_with_local_dc_flag_but_no_aggregate_dc_flag"],[1])
        self.assertAlmostEqual(d["windows"][0]["channels"][0]["dc_mean_fs"],.0625)
        self.assertAlmostEqual(d["windows"][1]["channels"][0]["dc_mean_fs"],-.0625)
    def test_rail_asymmetry_and_nonrail_mean(self):
        wav(self.path,[(32767,)]*400+[(-32768,)]*200+[(1024,)]*1400)
        code,d=self.run_review();self.assertEqual(code,1);row=d["aggregate_channels"][0]
        self.assertEqual(row["positive_rail_samples"],400);self.assertEqual(row["negative_rail_samples"],200)
        self.assertEqual(row["signed_rail_count_asymmetry"],200)
        self.assertAlmostEqual(row["exact_rail_fraction"],.3)
        self.assertAlmostEqual(row["nonrail_mean_fs"],.03125)
        self.assertAlmostEqual(row["signed_rail_sample_contribution_fs"],(400*32767-200*32768)/(2000*32768),places=9)
        self.assertAlmostEqual(row["mean_minus_nonrail_mean_fs"],row["dc_mean_fs"]-row["nonrail_mean_fs"],places=9)
    def test_all_rail_samples_nonrail_null(self):
        wav(self.path,[(32767,)]*2000)
        code,d=self.run_review();self.assertEqual(code,1)
        self.assertIsNone(d["aggregate_channels"][0]["nonrail_mean_fs"])
        self.assertIsNone(d["aggregate_channels"][0]["mean_minus_nonrail_mean_fs"])
    def test_zero_mean_pcm_widths_partial_window(self):
        for width in [1,2,3,4]:
            with self.subTest(width=width):
                fs=1<<(width*8-1);wav(self.path,[(fs//4,),(-fs//4,)]*1000+[(0,)]*31,width)
                code,d=self.run_review();self.assertEqual(code,0);self.assertEqual(d["flagged_windows"],0)
                self.assertEqual(d["windows"][1]["frames"],31)
                self.assertEqual(d["aggregate_channels"][0]["dc_mean_fs"],0)
    def test_exact_asymmetric_digital_rails_8_bit(self):
        wav(self.path,[(127,),(-128,)]*1000,width=1)
        code,d=self.run_review(dc=.5,rails=1)
        self.assertEqual(code,0);row=d["aggregate_channels"][0]
        self.assertAlmostEqual(row["dc_mean_fs"],-1/256)
        self.assertEqual(row["positive_rail_samples"],1000);self.assertEqual(row["negative_rail_samples"],1000)
    def test_invalid_and_paths(self):
        wav(self.path,[(0,)]*2000)
        for kw in [{"dc":-1},{"dc":float("nan")},{"rails":1.2},{"win":100}]:
            with self.subTest(kw=kw),self.assertRaises(r.ReviewError):self.run_review(**kw)
        (self.root/"link.wav").symlink_to(self.path)
        for p in ("link.wav","../test.wav","/tmp/test.wav"):
            with self.subTest(p=p),self.assertRaises(r.ReviewError):r.review(self.root,p,250,.01,.01)
        raw=self.path.read_bytes();self.path.write_bytes(raw[:-2])
        with self.assertRaises(r.ReviewError):self.run_review()
if __name__=="__main__":unittest.main()
