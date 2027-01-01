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
    from PIL import Image,ImageDraw,ImageChops
except ImportError:
    Image=ImageDraw=ImageChops=None

@unittest.skipIf(Image is None,"Pillow unavailable")
class Compose(unittest.TestCase):
    def compose(self,a,b):
        return Image.open(io.BytesIO(r.compose(a,b,Image,ImageDraw,ImageChops)))
    def test_equal_black_heatmap(self):
        a=Image.new("RGB",(128,64),"white")
        with self.compose(a,a) as out:
            self.assertEqual(out.size,(384,98));self.assertEqual(out.getpixel((260,40)),(0,0,0))
    def test_max_difference_known_ramp(self):
        a=Image.new("RGB",(128,64),(100,100,100));b=Image.new("RGB",(128,64),(185,90,100))
        with self.compose(a,b) as out:
            self.assertEqual(out.getpixel((4,40)),(100,100,100))
            self.assertEqual(out.getpixel((132,40)),(185,90,100))
            self.assertEqual(out.getpixel((260,40)),(255,0,0))
    def test_white_heatmap(self):
        with self.compose(Image.new("RGB",(128,64),"black"),Image.new("RGB",(128,64),"white")) as out:
            self.assertEqual(out.getpixel((260,40)),(255,255,255))
    def test_dimensions(self):
        with self.assertRaises(r.ReviewError):self.compose(Image.new("RGB",(128,64)),Image.new("RGB",(129,64)))
        with self.assertRaises(r.ReviewError):self.compose(Image.new("RGB",(64,64)),Image.new("RGB",(64,64)))
    def test_png_no_clobber(self):
        a=Image.new("RGB",(128,64),"black");data=r.compose(a,a,Image,ImageDraw,ImageChops)
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp);r.write_new_png(tmp,"result.png",data)
            self.assertEqual((p/"result.png").read_bytes(),data)
            with self.assertRaises(r.ReviewError):r.write_new_png(tmp,"result.png",data)
            self.assertEqual((p/"result.png").read_bytes(),data)
            (p/"link.png").symlink_to("result.png")
            with self.assertRaises(r.ReviewError):r.write_new_png(tmp,"link.png",data)
            with self.assertRaises(r.ReviewError):r.write_new_png(tmp,"../result.png",data)

class Inputs(unittest.TestCase):
    def test_invalid_time(self):
        self.assertEqual(r.preview(".","x.mp4","y.mp4",float("nan"),0,"x.png")[0],2)
    def test_missing(self):
        with patch.object(r.shutil,"which",return_value=None):
            self.assertEqual(r.preview(".","x.mp4","y.mp4",0,0,"x.png")[1]["status"],"unavailable")
    def test_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp);(p/"x.mp4").write_bytes(b"x");(p/"link.mp4").symlink_to("x.mp4")
            for f in ["../x.mp4","link.mp4"]:
                with self.assertRaises(r.ReviewError):r.open_video(tmp,f)

@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe") and Image,"local tools unavailable")
class ActualTests(unittest.TestCase):
    def test_mp4(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)
            for name,color in [("a","white"),("b","black")]:
                subprocess.run(["ffmpeg","-nostdin","-v","error","-f","lavfi","-i",f"color={color}:s=128x64:r=10:d=1","-pix_fmt","yuv420p","-c:v","libx264","-threads","1",str(p/(name+".mp4"))],check=True,timeout=15)
            code,result=r.preview(tmp,"a.mp4","b.mp4",.1,.2,"result.png")
            self.assertEqual(code,0,result)
            with Image.open(p/"result.png") as image:
                self.assertEqual(image.size,(384,98))
                self.assertGreater(min(image.getpixel((260,40))),250)
            old=(p/"result.png").read_bytes()
            self.assertEqual(r.preview(tmp,"a.mp4","b.mp4",.1,.2,"result.png")[0],2)
            self.assertEqual((p/"result.png").read_bytes(),old)
            self.assertEqual(r.preview(tmp,"a.mp4","b.mp4",2,.2,"out.png")[0],2)
            self.assertFalse((p/"out.png").exists())
