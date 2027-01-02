import hashlib,io,json,os,subprocess,sys,tempfile,unittest
from pathlib import Path
from PIL import Image
from trim import trim,read_local,MAX_BYTES
def png(im,**kwargs):
    out=io.BytesIO();im.save(out,format='PNG',**kwargs);return out.getvalue()
def fixture():
    im=Image.new('RGBA',(8,7),(230,60,180,0))
    im.putpixel((2,3),(40,50,60,1));im.putpixel((5,2),(12,40,78,128));im.putpixel((4,4),(5,8,7,255))
    return im
class TrimTests(unittest.TestCase):
    def test_exact_pixel_crop_and_offset(self):
        im=fixture();raw,proof=trim(png(im),1)
        check=Image.open(io.BytesIO(raw));self.assertEqual(check.size,(6,5))
        self.assertEqual(proof['crop_xyxy_exclusive'],[1,1,7,6]);self.assertEqual(proof['placement_offset_xy_px'],[1,1])
        self.assertEqual(check.tobytes(),im.crop((1,1,7,6)).tobytes())
        self.assertEqual(proof['output_sha256'],hashlib.sha256(raw).hexdigest())
        self.assertEqual(proof['discarded_canvas_pixels'],26)
        self.assertEqual(proof['nonzero_alpha_pixels'],3)
    def test_faint_alpha_and_no_margin(self):
        result,proof=trim(png(fixture()),0)
        im=Image.open(io.BytesIO(result));self.assertEqual(proof['crop_xyxy_exclusive'],[2,2,6,5])
        self.assertEqual(im.getpixel((0,1)),(40,50,60,1))
        self.assertTrue(proof['alpha_restoration_exact'])
    def test_visual_reconstruction(self):
        im=fixture();data,proof=trim(png(im),1);cropped=Image.open(io.BytesIO(data))
        for color in ((0,0,0,255),(255,255,255,255)):
            expected=Image.alpha_composite(Image.new('RGBA',im.size,color),im)
            canvas=Image.new('RGBA',im.size,color);canvas.alpha_composite(cropped,tuple(proof['placement_offset_xy_px']))
            self.assertEqual(expected.tobytes(),canvas.tobytes())
    def test_full_canvas_noop(self):
        im=Image.new('RGBA',(3,2),(12,34,56,255))
        data,proof=trim(png(im),0);self.assertEqual(proof['discarded_canvas_pixels'],0)
        self.assertEqual(Image.open(io.BytesIO(data)).tobytes(),im.tobytes())
        with self.assertRaises(ValueError):trim(png(im),1)
    def test_empty_or_margin_impossible(self):
        for data,margin in [(png(Image.new('RGBA',(4,4))),0),(png(fixture()),3),(png(fixture()),True),(png(fixture()),129),(png(fixture()),-1)]:
            with self.assertRaises(ValueError):trim(data,margin)
    def test_invalid_inputs(self):
        for raw in (b'',b'x'*(MAX_BYTES+1),png(Image.new('RGB',(1,1))),png(Image.new('RGBA',(1025,1))),png(fixture(),icc_profile=b'metadata'),png(fixture(),save_all=True,append_images=[Image.new('RGBA',(8,7),'red')],duration=20)):
            with self.assertRaises(ValueError):trim(raw,0)
    def test_input_path_and_stdout_failure(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);(p/'asset.png').write_bytes(png(fixture()));orig=(p/'asset.png').read_bytes()
            (p/'link.png').symlink_to('asset.png');os.mkfifo(p/'pipe.png')
            with self.assertRaises(OSError):read_local(t,'link.png')
            with self.assertRaises(ValueError):read_local(t,'pipe.png')
            with self.assertRaises(ValueError):read_local(t,'../asset.png')
            script=Path(__file__).resolve().with_name('trim.py')
            args=[sys.executable,str(script),'--root',t,'--image','asset.png','--margin','1']
            good=subprocess.run(args,capture_output=True,check=True)
            self.assertEqual(Image.open(io.BytesIO(good.stdout)).size,(6,5));self.assertEqual(json.loads(good.stderr)['placement_offset_xy_px'],[1,1])
            bad=subprocess.run(args[:-1]+['3'],capture_output=True);self.assertEqual(bad.returncode,2);self.assertEqual(bad.stdout,b'')
            self.assertEqual((p/'asset.png').read_bytes(),orig);self.assertEqual(len(list(p.iterdir())),3)
if __name__=='__main__':unittest.main()
