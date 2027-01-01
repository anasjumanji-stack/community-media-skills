import importlib.util
from pathlib import Path
import sys,tempfile,unittest,wave
S=Path(__file__).resolve().parents[1]/"scripts";sys.path.insert(0,str(S))
spec=importlib.util.spec_from_file_location("stereo_corr_review",S/"review.py");r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)
def wav(path,frames,width=2,rate=8000):
    with wave.open(str(path),"wb") as w:
        w.setnchannels(len(frames[0]));w.setsampwidth(width);w.setframerate(rate)
        w.writeframes(b"".join(bytes([x+128]) if width==1 else int(x).to_bytes(width,"little",signed=True) for f in frames for x in f))
class Tests(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.path=self.root/"test.wav"
    def tearDown(self):self.tmp.cleanup()
    def review_fixture(self,min_corr=-.25,floor=-55,window=250):return r.review(self.root,"test.wav",window,min_corr,floor)
    def test_identical_and_anticorrelated_windows(self):
        a=[2000 if i%2 else -2000 for i in range(2000)]
        wav(self.path,[(x,x) for x in a]+[(x,-x) for x in a])
        code,d=self.review_fixture();self.assertEqual(code,1)
        self.assertEqual([x["correlation_zero_lag"] for x in d["windows"]],[1.,-1.])
        self.assertEqual(d["flagged_windows"],1)
    def test_zero_lag_uncorrelated_and_dc_centered(self):
        frames=[(1000+v,2000+w) for v,w in [(1000,1000),(1000,-1000),(-1000,1000),(-1000,-1000)]*500]
        wav(self.path,frames);code,d=self.review_fixture()
        self.assertEqual(code,0);self.assertEqual(d["windows"][0]["correlation_zero_lag"],0.)
        self.assertGreater(d["windows"][0]["right_mean_fs"],d["windows"][0]["left_mean_fs"])
    def test_constant_and_quiet_unassessable(self):
        wav(self.path,[(4000,2000 if i%2 else -2000) for i in range(2000)]+[(1 if i%2 else -1,1 if i%2 else -1) for i in range(2000)])
        code,d=self.review_fixture();self.assertEqual(code,1);self.assertEqual(d["assessable_windows"],0)
        self.assertEqual(d["windows"][0]["reason"],"zero_centered_variance")
        self.assertEqual(d["windows"][1]["reason"],"one_or_both_channels_below_ac_activity_floor")
        self.assertIsNone(d["windows"][1]["correlation_zero_lag"])
    def test_pcm_widths_partial_window_and_threshold(self):
        for w in (1,2,3,4):
            fs=1<<(w*8-1);frames=[(fs//2,fs//2),(-fs//2,-fs//2)]*1000+[(1,1),(-1,-1)]
            wav(self.path,frames,w)
            code,d=self.review_fixture(min_corr=1);self.assertEqual(code,0)
            self.assertEqual(d["windows"][0]["correlation_zero_lag"],1)
            self.assertEqual(d["windows"][1]["frames"],2)
    def test_requires_two_channels(self):
        for ch in [1,3]:
            wav(self.path,[tuple([2000]*ch)]*2000)
            with self.assertRaises(r.ReviewError):self.review_fixture()
    def test_invalid_and_truncated(self):
        wav(self.path,[(1000,1000)]*2000)
        for kw in [{"min_corr":1.1},{"floor":float("nan")},{"window":10}]:
            with self.subTest(kw=kw),self.assertRaises(r.ReviewError):self.review_fixture(**kw)
        (self.root/"link.wav").symlink_to(self.path)
        with self.assertRaises(r.ReviewError):r.review(self.root,"link.wav",250,-.25,-55)
        self.path.write_bytes(self.path.read_bytes()[:-4])
        with self.assertRaises(r.ReviewError):self.review_fixture()
if __name__=="__main__":unittest.main()
