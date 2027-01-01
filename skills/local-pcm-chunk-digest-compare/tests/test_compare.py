import importlib.util,hashlib,struct
from pathlib import Path
import sys,tempfile,unittest,wave
S=Path(__file__).resolve().parents[1]/"scripts";sys.path.insert(0,str(S))
spec=importlib.util.spec_from_file_location("pcm_chunk_compare",S/"compare.py");r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)
def wav(path,frames,width=2,rate=8000):
    frames=list(frames)
    with wave.open(str(path),"wb") as w:
        w.setnchannels(len(frames[0]));w.setsampwidth(width);w.setframerate(rate)
        raw=b"".join(bytes([v+128]) if width==1 else int(v).to_bytes(width,"little",signed=True) for f in frames for v in f)
        w.writeframes(raw)
    return raw
class Tests(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.a=self.root/"a.wav";self.b=self.root/"b.wav"
    def tearDown(self):self.tmp.cleanup()
    def review_fixture(self,chunk=64):return r.review(self.root,"a.wav","b.wav",chunk)
    def test_equal_chunks_partial_and_whole_digest(self):
        frames=[(i,-i) for i in range(147)]
        raw=wav(self.a,frames);wav(self.b,frames)
        # Add harmless RIFF ancillary chunk to one container, preserving the exact PCM.
        old=self.b.read_bytes();extra=b"JUNK"+struct.pack("<I",4)+b"abcd"
        changed=old[:4]+struct.pack("<I",len(old)+len(extra)-8)+old[8:]+extra;self.b.write_bytes(changed)
        self.assertNotEqual(self.a.read_bytes(),self.b.read_bytes())
        code,d=self.review_fixture();self.assertEqual(code,0);self.assertTrue(d["shape_match"])
        self.assertEqual(d["chunk_count"],3);self.assertEqual(d["chunks"][-1]["left_frames"],19)
        self.assertEqual(d["left_full_pcm_sha256"],hashlib.sha256(raw).hexdigest())
        self.assertEqual(d["chunks"][1]["right_pcm_sha256"],hashlib.sha256(raw[64*4:128*4]).hexdigest())
    def test_exact_first_differing_interleaved_frame(self):
        a=[(i,-i) for i in range(180)];b=a.copy();b[64]=(64,99);b[131]=(131,88)
        wav(self.a,a);wav(self.b,b);code,d=self.review_fixture()
        self.assertEqual(code,1);self.assertEqual(d["first_differing_frame"],64);self.assertEqual(d["first_difference_kind"],"pcm_bytes")
        self.assertEqual(d["differing_chunk_count"],2)
        self.assertEqual(d["chunks"][2]["first_differing_frame"],131)
    def test_length_mismatch_shared_prefix_and_missing_frame(self):
        a=[(i,) for i in range(145)];wav(self.a,a);wav(self.b,a[:72])
        code,d=self.review_fixture();self.assertEqual(code,1);self.assertFalse(d["shape_match"])
        self.assertEqual(d["first_differing_frame"],72);self.assertEqual(d["first_difference_kind"],"frame_missing_right")
        self.assertIsNone(d["chunks"][2]["right_pcm_sha256"])
        b=a[:72];b[10]=(999,);wav(self.b,b)
        _,d=self.review_fixture();self.assertEqual(d["first_differing_frame"],10);self.assertEqual(d["first_difference_kind"],"pcm_bytes")
    def test_format_mismatch_no_compare(self):
        wav(self.a,[(1,)]*100,2,8000);wav(self.b,[(1,1)]*100,3,16000)
        code,d=self.review_fixture();self.assertEqual(code,1);self.assertFalse(d["format_match"]);self.assertEqual(d["chunks"],[])
        self.assertIsNone(d["first_differing_frame"])
        self.assertEqual(set(d["format_differences"]),{"channels","bits_per_sample","sample_rate_hz"})
    def test_widths_and_unsigned_pcm_exact(self):
        for width in (1,2,3,4):
            with self.subTest(width=width):
                fs=1<<(width*8-1);frames=[(fs-1,),(-fs,),(0,)]*30
                raw=wav(self.a,frames,width);wav(self.b,frames,width)
                code,d=self.review_fixture();self.assertEqual(code,0);self.assertEqual(d["left_full_pcm_sha256"],hashlib.sha256(raw).hexdigest())
    def test_bounds_symlink_truncated(self):
        wav(self.a,[(1,)]*100);wav(self.b,[(1,)]*100)
        for chunk in (0,63,65537,True):
            with self.subTest(chunk=chunk),self.assertRaises(r.ReviewError):self.review_fixture(chunk)
        (self.root/"link.wav").symlink_to(self.a)
        with self.assertRaises(r.ReviewError):r.review(self.root,"link.wav","b.wav",64)
        self.b.write_bytes(self.b.read_bytes()[:-2])
        with self.assertRaises(r.ReviewError):self.review_fixture()
if __name__=="__main__":unittest.main()
