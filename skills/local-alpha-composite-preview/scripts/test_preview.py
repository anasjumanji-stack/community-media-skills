import io,os,subprocess,sys,tempfile,unittest
from pathlib import Path
from PIL import Image
from preview import preview,read_local,MAX_BYTES
def png(im,**kw):
    o=io.BytesIO();im.save(o,format='PNG',**kw);return o.getvalue()
def fixture():
    im=Image.new('RGBA',(3,1));im.putdata([(240,1,3,0),(255,0,0,128),(12,34,56,255)]);return png(im)
class PreviewTests(unittest.TestCase):
    def test_composite_exact(self):
        im=Image.open(io.BytesIO(preview(fixture(),'000000','FFFFFF')))
        self.assertEqual(im.mode,'RGB');self.assertEqual(im.size,(6,1))
        self.assertEqual(list(im.getdata()),[(0,0,0),(128,0,0),(12,34,56),(255,255,255),(255,127,127),(12,34,56)])
    def test_hidden_rgb_irrelevant(self):
        a=Image.new('RGBA',(1,1),(255,0,0,0));b=Image.new('RGBA',(1,1),(0,0,255,0))
        self.assertEqual(preview(png(a),'112233','445566'),preview(png(b),'112233','445566'))
    def test_strict_bounds(self):
        for a,b in [('bad','FFFFFF'),('000000','000000'),('ABCDEF00','000000')]:
            with self.assertRaises(ValueError):preview(fixture(),a,b)
        for raw in (b'',b'x'*(MAX_BYTES+1),png(Image.new('RGB',(1,1))),png(Image.new('RGBA',(1025,1))),png(Image.new('RGBA',(2,2)),icc_profile=b'profile')):
            with self.assertRaises(ValueError):preview(raw,'000000','FFFFFF')
    def test_animated_rejected(self):
        raw=png(Image.new('RGBA',(2,2),'red'),save_all=True,append_images=[Image.new('RGBA',(2,2),'blue')],duration=100,loop=0)
        with self.assertRaises(ValueError):preview(raw,'000000','FFFFFF')
    def test_local_and_cli(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);(p/'art.png').write_bytes(fixture());before=(p/'art.png').read_bytes()
            (p/'link.png').symlink_to('art.png');os.mkfifo(p/'pipe.png')
            with self.assertRaises(OSError):read_local(t,'link.png')
            with self.assertRaises(ValueError):read_local(t,'pipe.png')
            with self.assertRaises(ValueError):read_local(t,'../art.png')
            script=Path(__file__).resolve().with_name('preview.py')
            args=[sys.executable,str(script),'--root',t,'--image','art.png','--background-a','000000','--background-b','FFFFFF']
            ok=subprocess.run(args,capture_output=True,check=True);self.assertEqual(Image.open(io.BytesIO(ok.stdout)).size,(6,1));self.assertEqual((p/'art.png').read_bytes(),before)
            bad=subprocess.run(args[:-1]+['000000'],capture_output=True);self.assertEqual(bad.returncode,2);self.assertEqual(bad.stdout,b'')
if __name__=='__main__':unittest.main()
