import io,json,os,struct,subprocess,sys,tempfile,unittest,wave
from pathlib import Path
from assemble import assemble,decode,parse,MAX_JSON
def wav(v,rate=8000,c=1,width=2):
    b=io.BytesIO()
    with wave.open(b,'wb') as w:w.setnchannels(c);w.setsampwidth(width);w.setframerate(rate);w.writeframes(v)
    return b.getvalue()
def manifest(slots,total=10,c=1,rate=8000):
    return json.dumps(dict(sample_rate=rate,channels=c,total_frames=total,slots=slots)).encode()
def slot(name,a,b):return dict(file=name,start=a,end=b)
class TestAssembly(unittest.TestCase):
    def setUp(self):self.t=tempfile.TemporaryDirectory();self.p=Path(self.t.name)
    def tearDown(self):self.t.cleanup()
    def put(self,name,samples,c=1,rate=8000,width=2):
        raw=struct.pack('<'+'h'*len(samples),*samples);(self.p/name).write_bytes(wav(raw,rate,c,width));return raw
    def test_exact_gaps_and_order(self):
        a=self.put('a.wav',[-32768,12]);b=self.put('b.wav',[32767,-14,20])
        inp=manifest([slot('b.wav',5,9),slot('a.wav',1,4)])
        n,data=decode(assemble(self.p,inp),8000,1)
        self.assertEqual(n,10);self.assertEqual(data,b'\0\0'+a+b'\0'*4+b+b'\0'*4)
    def test_stereo(self):
        a=self.put('a.wav',[1,-1,32767,-32768],c=2)
        n,data=decode(assemble(self.p,manifest([slot('a.wav',2,4)],c=2)),8000,2)
        self.assertEqual(data,b'\0'*8+a+b'\0'*24)
    def test_clip_too_long(self):
        self.put('a.wav',[1,2,3])
        with self.assertRaises(ValueError):assemble(self.p,manifest([slot('a.wav',0,2)]))
    def test_mismatch(self):
        for kw in ({'rate':16000},{'c':2},{'width':1}):
            self.put('a.wav',[1,2],**kw)
            with self.assertRaises(ValueError):assemble(self.p,manifest([slot('a.wav',0,5)]))
    def test_bounds_and_overlap(self):
        for v in [manifest([slot('a.wav',0,5),slot('b.wav',4,9)]),manifest([slot('a.wav',0,2),slot('a.wav',2,5)]),manifest([slot('../a.wav',0,5)]),manifest([slot('a.wav',True,5)]),manifest([slot('a.wav',0,11)]),b' '* (MAX_JSON+1),b'{"sample_rate":8000,"sample_rate":8000}']:
            with self.assertRaises(ValueError):parse(v)
    def test_symlink_fifo(self):
        self.put('a.wav',[1])
        (self.p/'link.wav').symlink_to('a.wav');os.mkfifo(self.p/'pipe.wav')
        with self.assertRaises(OSError):assemble(self.p,manifest([slot('link.wav',0,5)]))
        with self.assertRaises(ValueError):assemble(self.p,manifest([slot('pipe.wav',0,5)]))
    def test_truncated_pcm(self):
        a=self.put('a.wav',[1,2,3,4]);q=self.p/'a.wav';q.write_bytes(q.read_bytes()[:-1])
        with self.assertRaises(ValueError):assemble(self.p,manifest([slot('a.wav',0,5)]))
    def test_all_or_nothing_cli_and_inputs_stable(self):
        self.put('a.wav',[1,2]);original=(self.p/'a.wav').read_bytes()
        script=Path(__file__).resolve().with_name('assemble.py')
        good=subprocess.run([sys.executable,str(script),'--root',str(self.p)],input=manifest([slot('a.wav',0,2)]),capture_output=True,check=True)
        self.assertEqual(decode(good.stdout,8000,1)[0],10)
        bad=subprocess.run([sys.executable,str(script),'--root',str(self.p)],input=manifest([slot('a.wav',0,2),slot('missing.wav',3,5)]),capture_output=True)
        self.assertEqual(bad.returncode,2);self.assertEqual(bad.stdout,b'');self.assertEqual((self.p/'a.wav').read_bytes(),original);self.assertEqual(len(list(self.p.iterdir())),1)
if __name__=='__main__':unittest.main()
