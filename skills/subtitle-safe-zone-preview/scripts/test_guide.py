import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from guide import render,parse,validate,read_png,pillow_support,MAX_INPUT,SAFE_COLOR,INSIDE_COLOR,OUTSIDE_COLOR

SCRIPT=Path(__file__).resolve().with_name("guide.py")

def doc(**kwargs):
    d={"base":"frames/base.png","safe":{"x":10,"y":10,"width":80,"height":80},
       "blocks":[{"id":"inside","x":20,"y":20,"width":30,"height":20},
                 {"id":"outside","x":2,"y":2,"width":10,"height":10}],
       "stroke_px":2}
    d.update(kwargs)
    return d

class InputTests(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse(json.dumps(doc()).encode()),doc())

    def test_paths(self):
        for p in ("../x.png","/tmp/x.png","frames/.hidden.png","frame.jpg","frames//x.png"):
            with self.assertRaises(ValueError): validate(doc(base=p))

    def test_rect_invalid(self):
        d=doc()
        for key,val in (("x",-1),("width",0),("height",True)):
            candidate=doc()
            candidate["safe"][key]=val
            with self.assertRaises(ValueError): validate(candidate)

    def test_duplicates_and_caps(self):
        with self.assertRaises(ValueError): parse(b" "*(MAX_INPUT+1))
        with self.assertRaises(ValueError): parse(b'{"base":"a.png","base":"b.png"}')
        with self.assertRaises(ValueError): validate(doc(blocks=doc()["blocks"]*51))
        with self.assertRaises(ValueError): validate(doc(blocks=[doc()["blocks"][0]]*2))

class GuideTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try: cls.Image,_=pillow_support()
        except ValueError: raise unittest.SkipTest("existing Pillow unavailable")
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.previous=os.getcwd()
        os.chdir(self.temp.name)
        Path("frames").mkdir()
        self.Image.new("RGB",(100,100),(255,255,0)).save("frames/base.png")
    def tearDown(self):
        os.chdir(self.previous)
        self.temp.cleanup()

    def test_actual_guide_and_base_unchanged(self):
        before=Path("frames/base.png").read_bytes()
        data,result=render(doc())
        with self.Image.open(io.BytesIO(data)) as im:
            self.assertEqual(im.mode,"RGBA")
            self.assertEqual(im.size,(100,100))
            self.assertEqual(im.getpixel((0,0)),(0,0,0,0))
            self.assertEqual(im.getpixel((10,50)),SAFE_COLOR)
            self.assertEqual(im.getpixel((20,20)),INSIDE_COLOR)
            self.assertEqual(im.getpixel((2,2)),OUTSIDE_COLOR)
            self.assertEqual(im.getpixel((25,25)),(0,0,0,0))
        self.assertEqual(result["blocks_outside_safe"],1)
        self.assertFalse(result["final_video_verified"])
        self.assertEqual(Path("frames/base.png").read_bytes(),before)

    def test_exact_safe_edge_inside(self):
        d=doc(blocks=[{"id":"edge","x":10,"y":10,"width":80,"height":80}])
        self.assertEqual(render(d)[1]["blocks_outside_safe"],0)

    def test_outside_canvas_rejected(self):
        d=doc()
        d["blocks"][0]["x"]=99
        with self.assertRaises(ValueError): render(d)
        d=doc()
        d["safe"]["width"]=100
        with self.assertRaises(ValueError): render(d)

    def test_intersections_and_touching(self):
        d=doc(blocks=[{"id":"a","x":20,"y":20,"width":10,"height":10},
                      {"id":"b","x":30,"y":20,"width":10,"height":10},
                      {"id":"c","x":25,"y":20,"width":10,"height":10}])
        self.assertEqual(render(d)[1]["intersecting_block_pairs"],2)

    def test_empty_blocks(self):
        self.assertEqual(render(doc(blocks=[]))[1]["blocks"],0)

    def test_symlink_fifo_wrong_signature(self):
        os.symlink("base.png","frames/link.png")
        os.mkfifo("frames/fifo.png")
        Path("frames/bad.png").write_bytes(b"wrong file")
        with self.assertRaises(OSError): read_png("frames/link.png")
        with self.assertRaises(ValueError): read_png("frames/fifo.png")
        with self.assertRaises(ValueError): read_png("frames/bad.png")

    def test_cli_success_no_output_on_failure(self):
        for payload,success in ((doc(),True),(doc(base="absent.png"),False)):
            r=subprocess.run([sys.executable,str(SCRIPT)],input=json.dumps(payload).encode(),
                             capture_output=True,timeout=10)
            if success:
                self.assertEqual(r.returncode,0)
                self.assertTrue(r.stdout.startswith(b"\x89PNG\r\n\x1a\n"))
                self.assertEqual(json.loads(r.stderr)["blocks_outside_safe"],1)
            else:
                self.assertEqual(r.returncode,2)
                self.assertEqual(r.stdout,b"")

if __name__=="__main__":
    unittest.main()
