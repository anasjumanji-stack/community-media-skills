import importlib.util,math
from pathlib import Path
import sys,tempfile,unittest,wave
S=Path(__file__).resolve().parents[1]/"scripts";sys.path.insert(0,str(S))
spec=importlib.util.spec_from_file_location("headroom_review",S/"review.py");r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)
def wav(path,frames,width=2,rate=8000):
    with wave.open(str(path),"wb") as w:
        w.setnchannels(len(frames[0]));w.setsampwidth(width);w.setframerate(rate)
        w.writeframes(b"".join(bytes([x+128]) if width==1 else int(x).to_bytes(width,"little",signed=True) for f in frames for x in f))
class Tests(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.path=self.root/"test.wav"
    def tearDown(self):self.tmp.cleanup()
    def review_fixture(self,target=-3,margin=1,window=250):return r.review(self.root,"test.wav",window,target,margin)
    def test_local_negative_headroom_and_partial(self):
        wav(self.path,[(16384,)]*2000+[(-32768,)]*100)
        code,d=self.review_fixture();self.assertEqual(code,1)
        a,b=[x["channels"][0] for x in d["windows"]]
        self.assertAlmostEqual(a["headroom_to_target_db"],-3-20*math.log10(.5),places=5)
        self.assertFalse(a["flag"]);self.assertEqual(b["headroom_to_target_db"],-3)
        self.assertTrue(b["exceeds_declared_target"]);self.assertEqual(d["windows"][1]["frames"],100)
    def test_positive_but_insufficient_margin(self):
        wav(self.path,[(16384,)]*2000);code,d=self.review_fixture(target=-5,margin=2)
        row=d["windows"][0]["channels"][0];self.assertEqual(code,1)
        self.assertGreater(row["headroom_to_target_db"],0);self.assertFalse(row["exceeds_declared_target"]);self.assertTrue(row["flag"])
    def test_exact_threshold_equality(self):
        wav(self.path,[(-32768,)]*2000)
        code,d=self.review_fixture(target=0,margin=0);self.assertEqual(code,0);self.assertEqual(d["flagged_windows"],0)
    def test_zero_unbounded_and_mixed_channels(self):
        wav(self.path,[(0,0)]*2000);code,d=self.review_fixture();self.assertEqual(code,1)
        for x in d["windows"][0]["channels"]:self.assertIsNone(x["headroom_to_target_db"]);self.assertTrue(x["unbounded_headroom_from_exact_zero_peak"])
        wav(self.path,[(0,8000)]*2000);code,d=self.review_fixture();self.assertEqual(code,0)
        self.assertEqual(d["nonzero_channel_windows"],1)
    def test_pcm_widths(self):
        for w in (1,2,3,4):
            fs=1<<(w*8-1);wav(self.path,[(fs//2,)]*2000,w)
            _,d=self.review_fixture(target=0,margin=0)
            self.assertAlmostEqual(d["windows"][0]["channels"][0]["headroom_to_target_db"],20*math.log10(2),places=5)
    def test_invalid_and_truncated(self):
        wav(self.path,[(1000,)]*2000)
        for kw in [{"target":1},{"target":float("nan")},{"margin":-1},{"window":1}]:
            with self.subTest(kw=kw),self.assertRaises(r.ReviewError):self.review_fixture(**kw)
        (self.root/"link.wav").symlink_to(self.path)
        with self.assertRaises(r.ReviewError):r.review(self.root,"link.wav",250,-3,1)
        self.path.write_bytes(self.path.read_bytes()[:-2])
        with self.assertRaises(r.ReviewError):self.review_fixture()
if __name__=="__main__":unittest.main()
