import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from composite import composite, validate, parse, read_png, pillow_image, MAX_INPUT

SCRIPT = Path(__file__).resolve().with_name("composite.py")

def doc(**kwargs):
    d = {"base":"frames/base.png","overlay":"frames/overlay.png","x":1,"y":1}
    d.update(kwargs)
    return d

class Inputs(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse(json.dumps(doc()).encode()), doc())

    def test_paths(self):
        for path in ("/tmp/x.png","../x.png","frames/.x.png","frames//x.png","x.jpg","x..png"):
            with self.subTest(path=path), self.assertRaises(ValueError): validate(doc(base=path))

    def test_coords(self):
        for value in (-1, 1.5, True, 4000001):
            with self.assertRaises(ValueError): validate(doc(x=value))

    def test_duplicate_fields_and_cap(self):
        with self.assertRaises(ValueError): parse(b'{"base":"a.png","base":"b.png"}')
        with self.assertRaises(ValueError): parse(b" "*(MAX_INPUT+1))

class RenderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.Image = pillow_image()
        except ValueError:
            raise unittest.SkipTest("existing Pillow unavailable")
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.previous = os.getcwd()
        os.chdir(self.temp.name)
        Path("frames").mkdir()
        self.Image.new("RGB",(4,4),(0,0,255)).save("frames/base.png")
        over = self.Image.new("RGBA",(2,2),(0,0,0,0))
        over.putpixel((0,0),(255,0,0,128))
        over.save("frames/overlay.png")
    def tearDown(self):
        os.chdir(self.previous)
        self.temp.cleanup()

    def test_actual_pixels_and_unchanged_files(self):
        before = [Path(p).read_bytes() for p in ("frames/base.png","frames/overlay.png")]
        out = composite(doc())
        with self.Image.open(io.BytesIO(out)) as im:
            self.assertEqual(im.mode, "RGBA")
            self.assertEqual(im.getpixel((1,1)), (128,0,127,255))
            self.assertEqual(im.getpixel((0,0)), (0,0,255,255))
            self.assertEqual(im.getpixel((2,2)), (0,0,255,255))
        self.assertEqual(before,[Path(p).read_bytes() for p in ("frames/base.png","frames/overlay.png")])

    def test_rgba_base(self):
        self.Image.new("RGBA",(4,4),(0,0,0,0)).save("frames/base.png")
        with self.Image.open(io.BytesIO(composite(doc()))) as im:
            self.assertEqual(im.getpixel((1,1)),(255,0,0,128))
            self.assertEqual(im.getpixel((0,0)),(0,0,0,0))

    def test_exact_edge_and_overflow(self):
        composite(doc(x=2,y=2))
        with self.assertRaises(ValueError): composite(doc(x=3,y=2))

    def test_opaque_or_invisible_overlay_rejected(self):
        for alpha in (0,255):
            self.Image.new("RGBA",(2,2),(255,0,0,alpha)).save("frames/overlay.png")
            with self.assertRaises(ValueError): composite(doc())

    def test_non_rgba_overlay_rejected(self):
        self.Image.new("RGB",(2,2)).save("frames/overlay.png")
        with self.assertRaises(ValueError): composite(doc())

    def test_symlink_and_fifo(self):
        os.symlink("base.png","frames/link.png")
        os.mkfifo("frames/fifo.png")
        with self.assertRaises(OSError): read_png("frames/link.png")
        with self.assertRaises(ValueError): read_png("frames/fifo.png")

    def test_hardlink_same_file(self):
        os.link("frames/base.png","frames/alias.png")
        with self.assertRaises(ValueError): composite(doc(overlay="frames/alias.png"))

    def test_wrong_file_signature(self):
        Path("frames/bad.png").write_bytes(b"not real png")
        with self.assertRaises(ValueError): read_png("frames/bad.png")

    def test_color_metadata_mismatch(self):
        from PIL.PngImagePlugin import PngInfo
        metadata = PngInfo()
        metadata.add(b"sRGB", b"\x00")
        self.Image.new("RGB",(4,4)).save("frames/base.png", pnginfo=metadata)
        with self.assertRaises(ValueError): composite(doc())

    def test_cli_binary_stdout_or_empty_on_error(self):
        for payload, success in ((doc(),True),(doc(x=10),False)):
            r = subprocess.run([sys.executable,str(SCRIPT)],input=json.dumps(payload).encode(),
                               capture_output=True, timeout=10)
            if success:
                self.assertEqual(r.returncode,0)
                self.assertTrue(r.stdout.startswith(b"\x89PNG\r\n\x1a\n"))
            else:
                self.assertEqual(r.returncode,2)
                self.assertEqual(r.stdout,b"")

if __name__ == "__main__":
    unittest.main()
