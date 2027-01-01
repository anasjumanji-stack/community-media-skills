import importlib.util,math
from pathlib import Path
import sys,tempfile,unittest,wave
S=Path(__file__).resolve().parents[1]/"scripts";sys.path.insert(0,str(S))
spec=importlib.util.spec_from_file_location("env_review",S/"review.py");r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)
def wav(path,frames,width=2,rate=8000):
    with wave.open(str(path),"wb") as w:
        w.setnchannels(len(frames[0]));w.setsampwidth(width);w.setframerate(rate)
        w.writeframes(b"".join(bytes([v+128]) if width==1 else int(v).to_bytes(width,"little",signed=True) for f in frames for v in f))
class Tests(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.path=self.root/"test.wav"
    def tearDown(self):self.tmp.cleanup()
    def review_fixture(self,jump=3,floor=-60,window=250):return r.review(self.root,"test.wav",window,jump,floor)
    def test_known_signed_jumps_and_partial(self):
        wav(self.path,[(1000,)]*2000+[(2000,)]*2000+[(1000,)]*333)
        code,d=self.review_fixture();self.assertEqual(code,1);self.assertEqual(d["flagged_boundary_count"],2)
        a,b=d["adjacent_transitions"];self.assertAlmostEqual(a["channels"][0]["signed_rms_jump_db"],20*math.log10(2),places=5)
        self.assertAlmostEqual(b["channels"][0]["signed_rms_jump_db"],-20*math.log10(2),places=5)
        self.assertEqual(a["boundary_frame"],2000);self.assertEqual(b["next_frames"],333)
    def test_quiet_not_bridged(self):
        wav(self.path,[(1000,)]*2000+[(0,)]*2000+[(8000,)]*2000)
        code,d=self.review_fixture();self.assertEqual(code,1)
        self.assertEqual(d["assessable_channel_pairs"],0);self.assertEqual(d["flagged_boundary_count"],0)
        self.assertTrue(all(t["channels"][0]["signed_rms_jump_db"] is None for t in d["adjacent_transitions"]))
    def test_per_channel_independent(self):
        wav(self.path,[(1000,2000)]*2000+[(2000,2000)]*2000)
        code,d=self.review_fixture();self.assertEqual(code,1)
        a,b=d["adjacent_transitions"][0]["channels"];self.assertTrue(a["flag"]);self.assertFalse(b["flag"])
    def test_one_window_unassessable(self):
        wav(self.path,[(8000,)]*100);code,d=self.review_fixture()
        self.assertEqual(code,1);self.assertEqual(d["adjacent_pairs_count"],0)
    def test_pcm_widths_no_false_jump(self):
        for width in (1,2,3,4):
            fs=1<<(width*8-1);wav(self.path,[(fs//4,-fs//4)]*4000,width)
            code,d=self.review_fixture();self.assertEqual(code,0)
            self.assertEqual(d["adjacent_transitions"][0]["channels"][0]["signed_rms_jump_db"],0)
    def test_invalid_truncated_symlink(self):
        wav(self.path,[(1000,)]*4000)
        for kw in [{"jump":0},{"jump":float("nan")},{"floor":-120},{"window":100}]:
            with self.subTest(kw=kw),self.assertRaises(r.ReviewError):self.review_fixture(**kw)
        (self.root/"link.wav").symlink_to(self.path)
        with self.assertRaises(r.ReviewError):r.review(self.root,"link.wav",250,3,-60)
        self.path.write_bytes(self.path.read_bytes()[:-2])
        with self.assertRaises(r.ReviewError):self.review_fixture()
if __name__=="__main__":unittest.main()
