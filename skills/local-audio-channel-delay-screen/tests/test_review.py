import importlib.util,random
from pathlib import Path
import sys,tempfile,unittest,wave
S=Path(__file__).resolve().parents[1]/"scripts";sys.path.insert(0,str(S))
spec=importlib.util.spec_from_file_location("delay_screen_review",S/"review.py");r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)
def wav(path,frames,width=2,rate=8000):
    with wave.open(str(path),"wb") as w:
        w.setnchannels(len(frames[0]));w.setsampwidth(width);w.setframerate(rate)
        w.writeframes(b"".join(bytes([x+128]) if width==1 else int(x).to_bytes(width,"little",signed=True) for f in frames for x in f))
class Tests(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.path=self.root/"test.wav";self.x=[random.Random(174+i).randint(-15000,15000) for i in range(2048)]
    def tearDown(self):self.tmp.cleanup()
    def review_fixture(self,start=0,frames=2048,lag=16,floor=-55,peak=.65,margin=.03,separation=2):return r.review(self.root,"test.wav",start,frames,lag,floor,peak,margin,separation)
    def set_delay(self,d,sign=1):
        x=self.x;y=[sign*x[i-d] if 0<=i-d<len(x) else 0 for i in range(len(x))]
        wav(self.path,list(zip(x,y)))
    def test_known_positive_lag_fixed_overlap(self):
        self.set_delay(7);code,d=self.review_fixture()
        self.assertEqual(code,0);b=d["best_observed_candidate"]
        self.assertEqual(b["lag_frames"],7);self.assertEqual(b["signed_correlation"],1.)
        self.assertEqual(d["analysis"]["paired_frames_per_lag"],2016)
        self.assertTrue(all(x["paired_frames"]==2016 for x in d["lag_results"]))
    def test_known_negative_lag_and_signed_peak(self):
        self.set_delay(-5,-1);code,d=self.review_fixture()
        self.assertEqual(code,0);b=d["best_observed_candidate"]
        self.assertEqual(b["lag_frames"],-5);self.assertEqual(b["signed_correlation"],-1.)
    def test_periodic_ambiguity(self):
        x=[8000,0,-8000,0]*512;wav(self.path,list(zip(x,x)))
        code,d=self.review_fixture()
        self.assertEqual(code,1);self.assertIn("ambiguous_competing_lags",d["flags"])
        self.assertEqual(d["best_observed_candidate"]["lag_frames"],0)
        self.assertTrue(any(abs(z["lag_frames"])==4 for z in d["competing_lag_candidates"]))
    def test_boundary_and_quiet(self):
        self.set_delay(8);code,d=self.review_fixture(lag=8)
        self.assertEqual(code,1);self.assertIn("best_peak_on_search_boundary",d["flags"])
        wav(self.path,[(0,100)]*2048);code,d=self.review_fixture()
        self.assertEqual(code,1);self.assertIsNone(d["best_observed_candidate"])
        self.assertEqual(d["reason"],"no_assessable_lags")
    def test_segment_selection(self):
        self.set_delay(7);code,d=self.review_fixture(start=500,frames=1000)
        self.assertEqual(code,0);self.assertEqual(d["analysis"]["segment_start_frame"],500)
        self.assertEqual(d["best_observed_candidate"]["lag_frames"],7)
    def test_invalid_budget_bounds_and_path(self):
        self.set_delay(3)
        for kw in [{"start":2000},{"lag":257},{"frames":24000,"lag":256},{"floor":float("nan")},{"separation":33}]:
            with self.subTest(kw=kw),self.assertRaises(r.ReviewError):self.review_fixture(**kw)
        (self.root/"link.wav").symlink_to(self.path)
        with self.assertRaises(r.ReviewError):r.review(self.root,"link.wav",0,2048,16,-55,.65,.03,2)
        wav(self.path,[(1000,)]*2048)
        with self.assertRaises(r.ReviewError):self.review_fixture()
if __name__=="__main__":unittest.main()
