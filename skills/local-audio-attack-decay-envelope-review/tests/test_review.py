import importlib.util
from pathlib import Path
import sys,tempfile,unittest,wave
S=Path(__file__).resolve().parents[1]/"scripts";sys.path.insert(0,str(S))
spec=importlib.util.spec_from_file_location("attack_decay_review",S/"review.py");r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)
def wav(path,frames,width=2,rate=8000):
    with wave.open(str(path),"wb") as w:
        w.setnchannels(len(frames[0]));w.setsampwidth(width);w.setframerate(rate)
        w.writeframes(b"".join(bytes([x+128]) if width==1 else int(x).to_bytes(width,"little",signed=True) for f in frames for x in f))
class Tests(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.path=self.root/"test.wav"
    def tearDown(self):self.tmp.cleanup()
    def review_fixture(self,start=0,end=960,window=20,low=-35,high=-12):return r.review(self.root,"test.wav",start,end,window,low,high)
    def test_observed_rise_fall_known_intervals(self):
        # 20ms = 160 frames. Levels cross low at 20ms, high at 40ms;
        # fall below high at 60ms and below low at 80ms.
        wav(self.path,[(v,) for v in (0,2000,12000,2000,0,0) for _ in range(160)])
        code,d=self.review_fixture();self.assertEqual(code,0)
        a=d["channel_results"][0];self.assertEqual(a["rise"]["duration_ms"],20)
        self.assertEqual(a["fall"]["duration_ms"],20)
        self.assertEqual(a["rise"]["start_frame"],160);self.assertEqual(a["fall"]["end_frame"],640)
    def test_same_window_and_missing_beginning(self):
        wav(self.path,[(v,) for v in (0,15000,15000,0,0,0) for _ in range(160)])
        code,d=self.review_fixture();self.assertEqual(code,0)
        self.assertTrue(d["channel_results"][0]["rise"]["same_window_resolution"])
        self.assertTrue(d["channel_results"][0]["fall"]["same_window_resolution"])
        code,d=self.review_fixture(start=160);self.assertEqual(code,1)
        self.assertFalse(d["channel_results"][0]["rise"]["available"]);self.assertTrue(d["channel_results"][0]["fall"]["available"])
    def test_incomplete_candidates_reset(self):
        # first low-high candidate falls below low; next rise completes; fall rebounds then completes.
        coords=list(range(0,1600,160));levels=[None,-25,None,-25,-8,-20,-8,-20,-45,-45]
        a=r.crossings(coords,levels,8000,-35,-12)
        self.assertEqual(a["rise"]["start_frame"],480);self.assertEqual(a["rise"]["end_frame"],640)
        self.assertEqual(a["fall"]["start_frame"],1120);self.assertEqual(a["fall"]["end_frame"],1280)
    def test_per_channel_quiet_and_partial(self):
        frames=[(v,0) for v in (0,2000,12000,2000,0,0) for _ in range(160)]+[(0,0)]*31
        wav(self.path,frames);code,d=self.review_fixture(end=991)
        self.assertEqual(code,1);self.assertEqual(d["channels_with_missing_rise_or_fall"],1)
        self.assertEqual(d["windows"][-1]["frames"],31)
        self.assertIsNone(d["channel_results"][1]["rise"]["duration_ms"])
    def test_pcm_widths(self):
        for width in (1,2,3,4):
            fs=1<<(width*8-1);wav(self.path,[(int(v*fs),) for v in (0,.06,.4,.06,0,0) for _ in range(160)],width)
            code,d=self.review_fixture();self.assertEqual(code,0)
            self.assertEqual(d["channel_results"][0]["rise"]["duration_ms"],20)
    def test_invalid_paths_and_truncated(self):
        wav(self.path,[(0,)]*960)
        for kw in [{"start":960},{"end":1000},{"low":-5,"high":-12},{"high":float("nan")},{"window":1}]:
            with self.subTest(kw=kw),self.assertRaises(r.ReviewError):self.review_fixture(**kw)
        (self.root/"link.wav").symlink_to(self.path)
        with self.assertRaises(r.ReviewError):r.review(self.root,"link.wav",0,960,20,-35,-12)
        self.path.write_bytes(self.path.read_bytes()[:-2])
        with self.assertRaises(r.ReviewError):self.review_fixture()
if __name__=="__main__":unittest.main()
