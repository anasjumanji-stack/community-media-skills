import importlib.util
from pathlib import Path
import sys,tempfile,unittest,wave
S=Path(__file__).resolve().parents[1]/"scripts";sys.path.insert(0,str(S))
spec=importlib.util.spec_from_file_location("dropout_review",S/"review.py");r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)
def wav(path,frames,width=2,rate=8000):
    with wave.open(str(path),"wb") as w:
        w.setnchannels(len(frames[0]));w.setsampwidth(width);w.setframerate(rate)
        w.writeframes(b"".join(bytes([v+128]) if width==1 else int(v).to_bytes(width,"little",signed=True) for f in frames for v in f))
class Tests(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.path=self.root/"test.wav"
    def tearDown(self):self.tmp.cleanup()
    def review_fixture(self,min_ms=100,decl=(),none=True):return r.review(self.root,"test.wav",min_ms,decl,none)
    def test_chunk_boundary_tail_and_per_channel(self):
        # left run crosses 4096-frame read boundary; right tail exactly 800 frames (=100ms)
        frames=[(0 if 3900<=i<4800 else 1,0 if 5200<=i<6000 else 1) for i in range(6000)]
        wav(self.path,frames);code,d=self.review_fixture();self.assertEqual(code,1)
        self.assertEqual([(x["channel"],x["start_frame"],x["end_frame_exclusive"]) for x in d["runs"]],[(1,3900,4800),(2,5200,6000)])
        self.assertEqual(d["flagged_zero_runs"],2);self.assertEqual(d["undeclared_qualifying_subruns"],2)
    def test_intentional_coverage_and_partial_short_uncovered(self):
        wav(self.path,[(0,0)]*2000)
        code,d=self.review_fixture(decl=[(1,0,2000),(2,400,1600)],none=False)
        self.assertEqual(code,0);a,b=d["runs"]
        self.assertEqual(a["coverage"],"fully_declared");self.assertEqual(b["coverage"],"partially_declared")
        self.assertEqual(b["declared_covered_frames"],1200);self.assertEqual(b["undeclared_qualifying_subruns"],[])
    def test_partial_qualifying_uncovered_and_all_channels_merge(self):
        wav(self.path,[(0,0)]*3000)
        code,d=self.review_fixture(decl=[(0,0,600),(0,500,1000),(1,1000,2000)],none=False)
        self.assertEqual(code,1);a,b=d["runs"]
        self.assertEqual(a["undeclared_qualifying_subruns"][0]["start_frame"],2000)
        self.assertEqual(b["undeclared_qualifying_subruns"][0]["start_frame"],1000)
        self.assertEqual(d["declared_silence_intervals"][0]["intervals"][0]["end_frame_exclusive"],2000)
    def test_exact_zero_not_low_amplitude_all_widths(self):
        for width in (1,2,3,4):
            wav(self.path,[(1,)]*800+[(0,)]*799+[(1,)]*20,width)
            code,d=self.review_fixture();self.assertEqual(code,0);self.assertEqual(d["qualifying_zero_runs"],0)
            self.assertEqual(d["per_channel_summary"][0]["total_exact_zero_samples"],799)
    def test_explicit_declaration_required_and_bounds(self):
        wav(self.path,[(0,)]*1000)
        for kw in [{"none":False},{"decl":[(1,0,100)],"none":True},{"decl":[(2,0,100)],"none":False},
                   {"decl":[(1,0,1001)],"none":False},{"decl":[(1,20,10)],"none":False},{"min_ms":0}]:
            with self.subTest(kw=kw),self.assertRaises(r.ReviewError):self.review_fixture(**kw)
        self.assertEqual(r.parse_declaration("0:0:800"),(0,0,800))
    def test_truncated_and_symlink(self):
        wav(self.path,[(0,)]*1000)
        (self.root/"link.wav").symlink_to(self.path)
        with self.assertRaises(r.ReviewError):r.review(self.root,"link.wav",100,(),True)
        self.path.write_bytes(self.path.read_bytes()[:-2])
        with self.assertRaises(r.ReviewError):self.review_fixture()
if __name__=="__main__":unittest.main()
