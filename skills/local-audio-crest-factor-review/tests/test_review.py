import importlib.util
import math
from pathlib import Path
import sys,tempfile,unittest,wave
S=Path(__file__).resolve().parents[1]/"scripts";sys.path.insert(0,str(S))
spec=importlib.util.spec_from_file_location("crest_review",S/"review.py");r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)
def wav(path,frames,width=2,rate=8000):
    with wave.open(str(path),"wb") as w:
        w.setnchannels(len(frames[0]));w.setsampwidth(width);w.setframerate(rate)
        w.writeframes(b"".join(bytes([x+128]) if width==1 else int(x).to_bytes(width,"little",signed=True) for f in frames for x in f))
class Tests(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.path=self.root/"test.wav"
    def tearDown(self):self.tmp.cleanup()
    def review_fixture(self,low=3,high=18,floor=-60,window=250):return r.review(self.root,"test.wav",window,low,high,floor)
    def test_constant_and_impulse_known_crest(self):
        wav(self.path,[(8000,)]*2000+[(16000,)]+[(0,)]*1999)
        code,d=self.review_fixture();self.assertEqual(code,1)
        a,b=[x["channels"][0] for x in d["windows"]]
        self.assertEqual(a["crest_factor_db"],0.);self.assertTrue(a["low_flag"])
        self.assertAlmostEqual(b["crest_factor_db"],10*math.log10(2000),places=5)
        self.assertTrue(b["high_flag"]);self.assertEqual(d["flagged_windows"],2)
    def test_quiet_unassessable(self):
        wav(self.path,[(0,1)]*2000);code,d=self.review_fixture()
        self.assertEqual(code,1);self.assertEqual(d["assessable_channel_windows"],0)
        self.assertTrue(all(x["crest_factor_db"] is None for x in d["windows"][0]["channels"]))
        self.assertEqual(d["flagged_windows"],0)
    def test_per_channel_not_balance_and_partial(self):
        wav(self.path,[(1000,8000)]*2000+[(2000,6000)]*13)
        code,d=self.review_fixture(low=0,high=0)
        self.assertEqual(code,0);self.assertEqual(d["windows"][1]["frames"],13)
        self.assertEqual(d["assessable_channel_windows"],4)
    def test_pcm_widths(self):
        for w in (1,2,3,4):
            fs=1<<(w*8-1);wav(self.path,[(fs//2,),(-fs//2,)]*1000,w)
            code,d=self.review_fixture(low=0,high=10);self.assertEqual(code,0)
            self.assertEqual(d["windows"][0]["channels"][0]["crest_factor_db"],0)
    def test_window_threshold_crossing_and_summary(self):
        frames=[(10000 if i%2 else 0,10000) for i in range(2000)]
        wav(self.path,frames);code,d=self.review_fixture(low=3,high=4)
        self.assertEqual(code,1)
        a,b=d["windows"][0]["channels"];self.assertAlmostEqual(a["crest_factor_db"],10*math.log10(2),places=5);self.assertFalse(a["flag"])
        self.assertTrue(b["low_flag"]);self.assertEqual(d["per_channel_summary"][1]["low_flags"],1)
    def test_invalid_and_truncated(self):
        wav(self.path,[(1000,)]*2000)
        for kw in [{"low":20,"high":3},{"low":float("nan")},{"floor":-101},{"window":12}]:
            with self.subTest(kw=kw),self.assertRaises(r.ReviewError):self.review_fixture(**kw)
        (self.root/"link.wav").symlink_to(self.path)
        with self.assertRaises(r.ReviewError):r.review(self.root,"link.wav",250,3,18,-60)
        self.path.write_bytes(self.path.read_bytes()[:-2])
        with self.assertRaises(r.ReviewError):self.review_fixture()
if __name__=="__main__":unittest.main()
