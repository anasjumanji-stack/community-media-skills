import importlib.util
import io
import pathlib
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
spec=importlib.util.spec_from_file_location("preview",pathlib.Path(__file__).parents[1]/"scripts/preview.py")
r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)
try:
    from PIL import Image,ImageDraw
except ImportError:
    Image=ImageDraw=None
A=[0,0,.5,1]; B=[.5,0,1,1]
@unittest.skipIf(Image is None,"Pillow unavailable")
class Compose(unittest.TestCase):
    def test_independent_crop(self):
        a=Image.new("RGB",(100,100),"red");a.paste("blue",(50,0,100,100))
        b=Image.new("RGB",(100,100),"red");b.paste("green",(50,0,100,100))
        raw,info=r.compose(a,b,A,B,128,128,Image,ImageDraw)
        self.assertEqual(info["reference"]["actual_crop_box_pixels"],(0,0,50,100))
        self.assertEqual(info["candidate"]["actual_crop_box_pixels"],(50,0,100,100))
        with Image.open(io.BytesIO(raw)) as got:
            self.assertEqual(got.size,(256,162));self.assertEqual(got.getpixel((64,100)),(255,0,0));self.assertEqual(got.getpixel((192,100)),(0,128,0))
            self.assertEqual(got.getpixel((0,100)),(58,58,58))
    def test_aspect_padding(self):
        with Image.new("RGB",(400,100),"white") as f:
            panel,meta=r.region(f,[0,0,1,1],128,128,Image)
            self.assertEqual(meta["resized_content_dimensions"],(128,32));self.assertEqual(meta["panel_content_offset"],[0,48])
            self.assertFalse(meta["upscaled"]);panel.close()
    def test_tiny(self):
        with self.assertRaises(r.ReviewError):r.region(Image.new("RGB",(100,100)),[0,0,.005,.006],128,128,Image)
    def test_png_no_clobber(self):
        f=Image.new("RGB",(100,100));raw,_=r.compose(f,f,A,B,128,128,Image,ImageDraw)
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp);r.write_new_png(tmp,"out.png",raw)
            self.assertEqual((p/"out.png").read_bytes(),raw)
            with self.assertRaises(r.ReviewError):r.write_new_png(tmp,"out.png",raw)
            (p/"link.png").symlink_to("out.png")
            with self.assertRaises(r.ReviewError):r.write_new_png(tmp,"link.png",raw)
            with self.assertRaises(r.ReviewError):r.write_new_png(tmp,"../out.png",raw)
class Inputs(unittest.TestCase):
    def test_invalid(self):
        self.assertEqual(r.preview(".","a.mp4","b.mp4",0,0,A,B,20,128,"x.png")[0],2)
        self.assertEqual(r.preview(".","a.mp4","b.mp4",0,0,[0,0,2,1],B,128,128,"x.png")[0],2)
    def test_missing(self):
        with patch.object(r.shutil,"which",return_value=None):
            self.assertEqual(r.preview(".","a.mp4","b.mp4",0,0,A,B,128,128,"x.png")[1]["status"],"unavailable")
    def test_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp);(p/"x.mp4").write_bytes(b"x");(p/"link.mp4").symlink_to("x.mp4")
            for f in ["../x.mp4","link.mp4"]:
                with self.assertRaises(r.ReviewError):r.open_video(tmp,f)
@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe") and Image,"local tools unavailable")
class Actual(unittest.TestCase):
    def test_mp4(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)
            for name,color,size in [("a","white","128x64"),("b","black","64x128")]:
                subprocess.run(["ffmpeg","-nostdin","-v","error","-f","lavfi","-i",f"color={color}:s={size}:r=10:d=1","-pix_fmt","yuv420p","-c:v","libx264","-threads","1",str(p/(name+".mp4"))],check=True,timeout=15)
            code,result=r.preview(tmp,"a.mp4","b.mp4",.1,.2,A,B,128,128,"out.png")
            self.assertEqual(code,0,result)
            with Image.open(p/"out.png") as got:
                self.assertEqual(got.size,(256,162));self.assertGreater(min(got.getpixel((64,100))),245);self.assertLess(max(got.getpixel((192,100))),5)
            old=(p/"out.png").read_bytes()
            self.assertEqual(r.preview(tmp,"a.mp4","b.mp4",.1,.2,A,B,128,128,"out.png")[0],2)
            self.assertEqual((p/"out.png").read_bytes(),old)
