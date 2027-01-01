import importlib.util
from pathlib import Path
import sys,tempfile,unittest,wave
S=Path(__file__).resolve().parents[1]/"scripts";sys.path.insert(0,str(S))
spec=importlib.util.spec_from_file_location("near_rail_review",S/"review.py");r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)
def wav(path,frames,width=2,rate=8000):
    with wave.open(str(path),"wb") as w:
        w.setnchannels(len(frames[0]));w.setsampwidth(width);w.setframerate(rate)
        w.writeframes(b"".join(bytes([v+128]) if width==1 else int(v).to_bytes(width,"little",signed=True) for f in frames for v in f))
class Tests(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.path=self.root/"test.wav"
    def tearDown(self):self.tmp.cleanup()
    def review_fixture(self,percent=95,minimum=8):return r.review(self.root,"test.wav",percent,minimum)
    def test_chunk_boundary_tail_mixed_polarity_channels(self):
        frames=[((32000 if i%2 else -32000) if 4090<=i<4110 else 0,32767 if 4992<=i<5000 else 0) for i in range(5000)]
        wav(self.path,frames);code,d=self.review_fixture()
        self.assertEqual(code,1);self.assertEqual([(x["channel"],x["start_frame"],x["end_frame_exclusive"]) for x in d["runs"]],[(1,4090,4110),(2,4992,5000)])
        self.assertEqual(d["runs"][0]["positive_samples"],10);self.assertEqual(d["runs"][0]["negative_samples"],10)
        self.assertEqual(d["maximum_run_samples_across_channels"],20)
        self.assertEqual(d["per_channel_summary"][0]["qualifying_total_ms"],2.5)
    def test_subthreshold_break_and_short_run_total(self):
        wav(self.path,[(32000,)]*5+[(0,)]+[(-32000,)]*7+[(100,)])
        code,d=self.review_fixture();self.assertEqual(code,0);s=d["per_channel_summary"][0]
        self.assertEqual(s["all_at_or_above_threshold_samples"],12);self.assertEqual(s["total_contiguous_runs"],2);self.assertEqual(s["longest_run_samples"],7)
        self.assertEqual(s["qualifying_runs"],0);self.assertEqual(s["qualifying_total_ms"],0)
    def test_cutoff_ceil_and_inclusive(self):
        c=r.cutoff(95,32768);self.assertEqual(c,31130)
        wav(self.path,[(c-1,)]*8+[(c,)]*8+[(0,)])
        code,d=self.review_fixture();self.assertEqual(code,1);self.assertEqual(d["runs"][0]["start_frame"],8)
    def test_100_percent_asymmetric_rail_all_widths(self):
        for width in (1,2,3,4):
            fs=1<<(width*8-1);wav(self.path,[(fs-1,)]*8+[(-fs,)]*8,width)
            code,d=self.review_fixture(percent=100);self.assertEqual(code,1);self.assertEqual(d["runs"][0]["start_frame"],8)
            self.assertEqual(d["runs"][0]["negative_samples"],8);self.assertEqual(d["minimum_absolute_sample_code"],fs)
    def test_exact_zero_not_near_rail(self):
        wav(self.path,[(0,)]*1000);code,d=self.review_fixture()
        self.assertEqual(code,0);self.assertEqual(d["qualifying_run_count"],0);self.assertEqual(d["maximum_run_samples_across_channels"],0)
    def test_invalid_and_truncated(self):
        wav(self.path,[(0,)]*1000)
        for kw in [{"percent":101},{"percent":float("nan")},{"percent":49},{"minimum":0},{"minimum":True}]:
            with self.subTest(kw=kw),self.assertRaises(r.ReviewError):self.review_fixture(**kw)
        (self.root/"link.wav").symlink_to(self.path)
        with self.assertRaises(r.ReviewError):r.review(self.root,"link.wav",95,8)
        self.path.write_bytes(self.path.read_bytes()[:-2])
        with self.assertRaises(r.ReviewError):self.review_fixture()
if __name__=="__main__":unittest.main()
