import importlib.util
from pathlib import Path
import sys,tempfile,unittest,wave
S=Path(__file__).resolve().parents[1]/"scripts";sys.path.insert(0,str(S))
spec=importlib.util.spec_from_file_location("transient_review",S/"review.py");r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)
def wav(path,frames,width=2,rate=8000):
    with wave.open(str(path),"wb") as w:
        w.setnchannels(len(frames[0]));w.setsampwidth(width);w.setframerate(rate)
        w.writeframes(b"".join(bytes([x+128]) if width==1 else int(x).to_bytes(width,"little",signed=True) for f in frames for x in f))
class Tests(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.path=self.root/"test.wav"
    def tearDown(self):self.tmp.cleanup()
    def review_fixture(self,high=-12,low=-24,spacing=50,window=10):return r.review(self.root,"test.wav",window,high,low,spacing)
    def test_hysteresis_and_exact_spacing(self):
        # 10 ms = 80 frames. High at windows 1, 3 (suppressed), and 6 (exact 50ms).
        values=[0,15000,0,15000,0,3000,15000,15000,0,3000,15000]
        wav(self.path,[(x,) for x in values for _ in range(80)])
        code,d=self.review_fixture()
        self.assertEqual(code,0)
        self.assertEqual([x["estimated_onset_seconds"] for x in d["accepted_events"]],[.01,.06])
        self.assertEqual([x["estimated_onset_seconds"] for x in d["suppressed_crossings"]],[.03,.10])
        self.assertEqual(d["accepted_events"][1]["spacing_since_previous_accepted_ms"],50)
    def test_intermediate_does_not_rearm_and_partial(self):
        vals=[15000,3000,15000,0,15000]
        frames=[(v,) for v in vals for _ in range(80)]+[(0,)]*13
        wav(self.path,frames)
        code,d=self.review_fixture(spacing=10);self.assertEqual(code,0)
        self.assertEqual(d["accepted_event_count"],2)
        self.assertEqual(d["analyzed_windows"],6)
    def test_stereo_strongest_channel_and_peak_position(self):
        frames=[(0,0)]*80+[(100,200)]*17+[(100,16000)]+[(100,200)]*62
        wav(self.path,frames);_,d=self.review_fixture()
        e=d["accepted_events"][0];self.assertEqual(e["strongest_channel"],2)
        self.assertEqual(e["peak_frame_in_window"],17);self.assertEqual(e["estimated_onset_frame"],80)
    def test_no_crossing(self):
        wav(self.path,[(0,)]*800);code,d=self.review_fixture()
        self.assertEqual(code,0);self.assertEqual(d["accepted_event_count"],0);self.assertIsNone(d["interval_summary"]["minimum_ms"])
    def test_pcm_all_widths(self):
        for width in (1,2,3,4):
            fs=1<<(width*8-1);wav(self.path,[(fs//2,)]*80,width);_,d=self.review_fixture()
            self.assertEqual(d["accepted_event_count"],1)
            self.assertAlmostEqual(d["accepted_events"][0]["peak_fs"],.5)
    def test_invalid_and_truncated(self):
        wav(self.path,[(1000,)]*80)
        for kw in [{"high":float("nan")},{"high":-25,"low":-24},{"window":1},{"spacing":1}]:
            with self.subTest(kw=kw),self.assertRaises(r.ReviewError):self.review_fixture(**kw)
        (self.root/"link.wav").symlink_to(self.path)
        with self.assertRaises(r.ReviewError):r.review(self.root,"link.wav",10,-12,-24,50)
        self.path.write_bytes(self.path.read_bytes()[:-2])
        with self.assertRaises(r.ReviewError):self.review_fixture()
if __name__=="__main__":unittest.main()
