import io,os,json,subprocess,sys,tempfile,unittest
from pathlib import Path
from PIL import Image
from review import review,read_local,MAX_BYTES
def png(im,**kwargs):
    o=io.BytesIO();im.save(o,format='PNG',**kwargs);return o.getvalue()
def fixture():
    im=Image.new('RGBA',(6,5),(200,12,240,0))
    im.putpixel((1,2),(4,5,6,16));im.putpixel((4,1),(0,0,0,255));im.putpixel((5,4),(50,100,30,10))
    return png(im)
class AlphaTests(unittest.TestCase):
    def test_measured_edges(self):
        r=review(fixture(),16,2)
        self.assertEqual(r['pixel_counts'],dict(fully_transparent=27,partial_alpha=2,fully_opaque=1,selected_support=2))
        self.assertEqual(r['bounds_xyxy_exclusive'],[1,1,5,3])
        self.assertEqual(r['margins_px'],dict(left=1,top=1,right=1,bottom=2))
        self.assertEqual(r['below_minimum_margin_edges'],['left','top','right'])
        self.assertEqual(r['review_status'],'MARGIN_REVIEW')
    def test_threshold_changes_bounds(self):
        self.assertEqual(review(fixture(),1)['bounds_xyxy_exclusive'],[1,1,6,5])
        r=review(fixture(),255)
        self.assertEqual(r['bounds_xyxy_exclusive'],[4,1,5,2]);self.assertEqual(r['pixel_counts']['selected_support'],1)
    def test_empty_support(self):
        r=review(png(Image.new('RGBA',(4,3),(1,2,3,0))),1,0)
        self.assertIsNone(r['bounds_xyxy_exclusive']);self.assertIsNone(r['margins_px']);self.assertIsNone(r['below_minimum_margin_edges'])
        self.assertEqual(r['review_status'],'EMPTY_SUPPORT_REVIEW')
    def test_full_canvas_and_holes(self):
        im=Image.new('RGBA',(4,4),(0,0,0,255));im.putpixel((1,1),(7,8,9,0))
        r=review(png(im),255,1)
        self.assertEqual(r['bounds_xyxy_exclusive'],[0,0,4,4]);self.assertEqual(r['pixel_counts']['selected_support'],15)
        self.assertEqual(r['below_minimum_margin_edges'],['left','top','right','bottom'])
    def test_rgb_irrelevant(self):
        a=png(Image.new('RGBA',(1,1),(200,3,4,127)));b=png(Image.new('RGBA',(1,1),(4,6,9,127)))
        self.assertEqual(review(a,127),review(b,127));self.assertFalse(review(a,127)['visual_quality_verified'])
    def test_invalid(self):
        for a,b in [(0,None),(256,None),(True,None),(10,True),(10,-1),(10,1025)]:
            with self.assertRaises(ValueError):review(fixture(),a,b)
        for raw in (b'',b'x'*(MAX_BYTES+1),png(Image.new('RGB',(1,1))),png(Image.new('RGBA',(1025,1))),
                    png(Image.new('RGBA',(2,2)),save_all=True,append_images=[Image.new('RGBA',(2,2),'red')],duration=100)):
            with self.assertRaises(ValueError):review(raw,1)
    def test_local_cli_and_no_writes(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);(p/'art.png').write_bytes(fixture());before=(p/'art.png').read_bytes()
            (p/'link.png').symlink_to('art.png');os.mkfifo(p/'pipe.png')
            with self.assertRaises(OSError):read_local(t,'link.png')
            with self.assertRaises(ValueError):read_local(t,'pipe.png')
            with self.assertRaises(ValueError):read_local(t,'../art.png')
            script=Path(__file__).resolve().with_name('review.py')
            args=[sys.executable,str(script),'--root',t,'--image','art.png','--threshold','16','--minimum-margin','2']
            r=subprocess.run(args,capture_output=True,check=True);self.assertEqual(json.loads(r.stdout)['bounds_xyxy_exclusive'],[1,1,5,3])
            bad=subprocess.run(args[:-1]+['-1'],capture_output=True);self.assertEqual(bad.returncode,2);self.assertFalse(json.loads(bad.stdout)['ok'])
            self.assertEqual((p/'art.png').read_bytes(),before);self.assertEqual(len(list(p.iterdir())),3)
if __name__=='__main__':unittest.main()
