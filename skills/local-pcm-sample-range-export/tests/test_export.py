import importlib.util,hashlib,struct
from pathlib import Path
import sys,tempfile,unittest,wave
S=Path(__file__).resolve().parents[1]/"scripts";sys.path.insert(0,str(S))
spec=importlib.util.spec_from_file_location("sample_range_export",S/"export.py");r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)
def wav(path,frames,width=2,rate=8000):
    with wave.open(str(path),"wb") as w:
        w.setnchannels(len(frames[0]));w.setsampwidth(width);w.setframerate(rate)
        raw=b"".join(bytes([x+128]) if width==1 else int(x).to_bytes(width,"little",signed=True) for f in frames for x in f);w.writeframes(raw)
    return raw
class Tests(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.input=self.root/"in.wav";self.out=self.root/"out.wav"
    def tearDown(self):self.tmp.cleanup()
    def export(self,start=53,end=201,output="out.wav",authorized=True):return r.export(self.root,"in.wav",start,end,output,authorized)
    def test_exact_selected_stereo_bytes_and_format(self):
        frames=[(i,-i) for i in range(300)];raw=wav(self.input,frames);before=self.input.read_bytes()
        d=self.export();expected=raw[53*4:201*4]
        self.assertEqual(d["output_frames"],148);self.assertEqual(d["verified_output_pcm_sha256"],hashlib.sha256(expected).hexdigest())
        with wave.open(str(self.out),"rb") as f:
            self.assertEqual((f.getnchannels(),f.getsampwidth(),f.getframerate(),f.getnframes()),(2,2,8000,148))
            self.assertEqual(f.readframes(400),expected)
        self.assertEqual(self.input.read_bytes(),before)
    def test_all_widths_exact_partial(self):
        for width in (1,2,3,4):
            fs=1<<(width*8-1);frames=[(0,),(-fs,),(fs-1,)]*100;raw=wav(self.input,frames,width)
            output=f"out{width}.wav";d=self.export(start=52,end=201,output=output)
            self.assertEqual(d["verified_output_pcm_sha256"],hashlib.sha256(raw[52*width:201*width]).hexdigest())
            with wave.open(str(self.root/output),"rb") as f:self.assertEqual(f.readframes(200),raw[52*width:201*width])
    def test_no_clobber_and_source_as_output_refused(self):
        wav(self.input,[(0,)]*300);before=self.input.read_bytes();self.out.write_bytes(b"keep")
        with self.assertRaises(r.ReviewError):self.export()
        with self.assertRaises(r.ReviewError):self.export(output="in.wav")
        self.assertEqual(self.input.read_bytes(),before);self.assertEqual(self.out.read_bytes(),b"keep")
    def test_explicit_authorization_and_invalid_range(self):
        wav(self.input,[(0,)]*300)
        for kw in [{"authorized":False},{"start":201},{"end":301},{"output":"../x.wav"}]:
            with self.subTest(kw=kw),self.assertRaises(r.ReviewError):self.export(**kw)
        self.assertFalse(self.out.exists())
    def test_nonclassic_format_refused(self):
        wav(self.input,[(0,)]*300);raw=bytearray(self.input.read_bytes());i=raw.index(b"fmt ")+8;raw[i:i+2]=struct.pack("<H",0xfffe);self.input.write_bytes(raw)
        with self.assertRaises(r.ReviewError):self.export()
        self.assertFalse(self.out.exists())
    def test_symlinks_and_truncation_no_output(self):
        wav(self.input,[(0,)]*300);link=self.root/"link.wav";link.symlink_to(self.input)
        with self.assertRaises(r.ReviewError):r.export(self.root,"link.wav",53,201,"out.wav",True)
        actual=self.root/"real.wav";actual.write_bytes(b"keep");self.out.symlink_to(actual)
        with self.assertRaises(r.ReviewError):self.export()
        self.assertEqual(actual.read_bytes(),b"keep");self.out.unlink()
        self.input.write_bytes(self.input.read_bytes()[:-16])
        with self.assertRaises(r.ReviewError):self.export(start=0,end=300)
        self.assertFalse(self.out.exists())
if __name__=="__main__":unittest.main()
