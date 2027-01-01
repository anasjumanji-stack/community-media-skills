import importlib.util,hashlib,struct,zlib
from pathlib import Path
import sys,tempfile,unittest,wave
S=Path(__file__).resolve().parents[1]/"scripts";sys.path.insert(0,str(S))
spec=importlib.util.spec_from_file_location("waveform_preview",S/"preview.py");r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)
def wav(path,frames,width=2,rate=8000):
    with wave.open(str(path),"wb") as w:
        w.setnchannels(len(frames[0]));w.setsampwidth(width);w.setframerate(rate)
        w.writeframes(b"".join(bytes([x+128]) if width==1 else int(x).to_bytes(width,"little",signed=True) for f in frames for x in f))
class Tests(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.input=self.root/"in.wav";self.out=self.root/"out.png"
    def tearDown(self):self.tmp.cleanup()
    def preview(self,start=0,end=127,chunk=50,output="out.png"):return r.preview(self.root,"in.wav",start,end,chunk,output)
    def test_measured_minmax_partial_and_png_valid(self):
        frames=[((i%17)-8,-i) for i in range(127)];wav(self.input,frames);before=self.input.read_bytes()
        d=self.preview();self.assertEqual(d["bin_count"],3)
        self.assertEqual(d["bins"][2]["end_frame_exclusive"],127)
        self.assertEqual(d["bins"][0]["channels"][1]["min_sample_code"],-49)
        self.assertEqual(d["bins"][0]["channels"][1]["max_sample_code"],0)
        self.assertEqual(d["bins"][1]["channels"][0]["min_sample_code"],-8)
        data=self.out.read_bytes();self.assertEqual(data[:8],b"\x89PNG\r\n\x1a\n")
        self.assertEqual(hashlib.sha256(data).hexdigest(),d["png_sha256"])
        w,h=struct.unpack(">II",data[16:24]);self.assertEqual((w,h),(d["png_width"],d["png_height"]))
        pos=8;idat=b""
        while pos<len(data):
            n=struct.unpack(">I",data[pos:pos+4])[0];kind=data[pos+4:pos+8];payload=data[pos+8:pos+8+n];crc=struct.unpack(">I",data[pos+8+n:pos+12+n])[0]
            self.assertEqual(zlib.crc32(kind+payload)&0xffffffff,crc)
            if kind==b"IDAT":idat+=payload
            pos+=12+n
        self.assertEqual(len(zlib.decompress(idat)),h*(1+3*w))
        self.assertEqual(self.input.read_bytes(),before)
    def test_selected_start_not_zero_and_zero_line_data(self):
        wav(self.input,[(1000,)]*20+[(0,)]*100+[(900,)]*30)
        d=self.preview(start=20,end=120,chunk=33)
        self.assertEqual(d["bins"][0]["start_frame"],20)
        self.assertTrue(all(x["channels"][0]["min_sample_code"]==0 and x["channels"][0]["max_sample_code"]==0 for x in d["bins"]))
    def test_no_clobber_existing_output(self):
        wav(self.input,[(0,)]*127);self.out.write_bytes(b"existing")
        with self.assertRaises(r.ReviewError):self.preview()
        self.assertEqual(self.out.read_bytes(),b"existing")
    def test_unsigned_and_other_widths(self):
        for width in (1,2,3,4):
            fs=1<<(width*8-1);wav(self.input,[(0,),(-fs,),(fs-1,)]*43,width)
            d=self.preview(end=129,chunk=50,output=f"out{width}.png")
            self.assertEqual(d["bins"][0]["channels"][0]["min_sample_code"],-fs)
            self.assertEqual(d["bins"][0]["channels"][0]["max_sample_code"],fs-1)
    def test_invalid_bounds_and_output_symlink(self):
        wav(self.input,[(0,)]*127)
        for kw in [{"end":128},{"chunk":0},{"output":"../x.png"},{"output":"x.wav"}]:
            with self.subTest(kw=kw),self.assertRaises(r.ReviewError):self.preview(**kw)
        actual=self.root/"real.png";actual.write_bytes(b"keep");self.out.symlink_to(actual)
        with self.assertRaises(r.ReviewError):self.preview()
        self.assertEqual(actual.read_bytes(),b"keep")
    def test_input_symlink_and_truncated_no_output(self):
        wav(self.input,[(0,)]*127);(self.root/"link.wav").symlink_to(self.input)
        with self.assertRaises(r.ReviewError):r.preview(self.root,"link.wav",0,127,50,"out.png")
        self.input.write_bytes(self.input.read_bytes()[:-2])
        with self.assertRaises(r.ReviewError):self.preview()
        self.assertFalse(self.out.exists())
if __name__=="__main__":unittest.main()
