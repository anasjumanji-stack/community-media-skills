import importlib.util,hashlib
from pathlib import Path
import sys,tempfile,unittest,wave
S=Path(__file__).resolve().parents[1]/"scripts";sys.path.insert(0,str(S))
spec=importlib.util.spec_from_file_location("coverage_review",S/"review.py");r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)
def wav(path,frames,width=2,rate=8000):
    with wave.open(str(path),"wb") as w:
        w.setnchannels(len(frames[0]));w.setsampwidth(width);w.setframerate(rate)
        raw=b"".join(bytes([x+128]) if width==1 else int(x).to_bytes(width,"little",signed=True) for f in frames for x in f)
        w.writeframes(raw)
    return raw
class Tests(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.a=self.root/"ref.wav";self.b=self.root/"candidate.wav";self.frames=[(i,-i) for i in range(300)]
    def tearDown(self):self.tmp.cleanup()
    def review_fixture(self,start=53,end=201,offset=10,chunk=64):return r.review(self.root,"ref.wav","candidate.wav",start,end,offset,chunk)
    def test_exact_selected_with_extra_candidate_audio(self):
        raw=wav(self.a,self.frames);wav(self.b,[(0,0)]*10+self.frames[53:201]+[(999,999)]*7)
        code,d=self.review_fixture();self.assertEqual(code,0);self.assertTrue(d["complete_exact_selected_pcm_coverage"])
        self.assertEqual(d["expected_reference_frames"],148);self.assertEqual(d["identical_frames"],148)
        self.assertEqual(d["candidate_leading_uncompared_frames"],10);self.assertEqual(d["candidate_trailing_uncompared_frames"],7)
        self.assertEqual(d["reference_selected_pcm_sha256"],hashlib.sha256(raw[53*4:201*4]).hexdigest())
        self.assertEqual(d["matching_chunk_count"],3)
    def test_fixed_offset_not_search_and_first_mismatch(self):
        wav(self.a,self.frames);b=[(0,0)]*10+self.frames[53:201];b[10+64]=(999,-999);wav(self.b,b)
        code,d=self.review_fixture();self.assertEqual(code,1);self.assertEqual(d["different_compared_frames"],1)
        self.assertEqual(d["first_difference"]["relative_frame"],64);self.assertEqual(d["first_difference"]["reference_frame"],117)
        self.assertEqual(d["first_difference"]["candidate_frame"],74)
        _,bad=self.review_fixture(offset=9);self.assertFalse(bad["complete_exact_selected_pcm_coverage"])
    def test_candidate_short_exact_prefix_and_empty_coverage(self):
        wav(self.a,self.frames);wav(self.b,[(0,0)]*10+self.frames[53:110])
        code,d=self.review_fixture();self.assertEqual(code,1);self.assertEqual(d["identical_frames"],57)
        self.assertEqual(d["missing_candidate_frames"],91);self.assertEqual(d["first_difference"]["kind"],"candidate_frame_absent")
        self.assertEqual(d["first_difference"]["reference_frame"],110)
        _,empty=self.review_fixture(offset=67);self.assertEqual(empty["compared_frames"],0);self.assertEqual(empty["missing_candidate_frames"],148)
    def test_format_mismatch_no_compare(self):
        wav(self.a,self.frames);wav(self.b,[(1,)]*200,width=3,rate=16000)
        code,d=self.review_fixture();self.assertEqual(code,1);self.assertFalse(d["format_match"])
        self.assertIsNone(d["compared_frames"]);self.assertIsNone(d["first_difference"])
    def test_pcm_widths_and_partial_chunks(self):
        for width in (1,2,3,4):
            fs=1<<(width*8-1);frames=[(fs-1,),(-fs,),(0,)]*100;wav(self.a,frames,width);wav(self.b,frames[53:201],width)
            code,d=self.review_fixture(offset=0);self.assertEqual(code,0);self.assertEqual(d["identical_frames"],148)
    def test_invalid_bounds_symlink_truncated(self):
        wav(self.a,self.frames);wav(self.b,self.frames)
        for kw in [{"start":201},{"end":301},{"offset":301},{"chunk":1}]:
            with self.subTest(kw=kw),self.assertRaises(r.ReviewError):self.review_fixture(**kw)
        (self.root/"link.wav").symlink_to(self.a)
        with self.assertRaises(r.ReviewError):r.review(self.root,"link.wav","candidate.wav",0,100,0,64)
        self.b.write_bytes(self.b.read_bytes()[:-32])
        with self.assertRaises(r.ReviewError):self.review_fixture(start=0,end=300,offset=0)
if __name__=="__main__":unittest.main()
