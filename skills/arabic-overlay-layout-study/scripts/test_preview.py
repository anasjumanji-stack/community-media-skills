import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
sys.dont_write_bytecode = True
import tempfile
import unittest
from unittest.mock import patch
from preview import validate, parse, render, load_font_file, pillow_support, MAX_INPUT

# Existing local neutral test asset is explicit; never downloaded or shipped.
TEST_FONT = Path("/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf")
SCRIPT = Path(__file__).resolve().with_name("preview.py")

def doc(**kwargs):
    d = {"font":"fonts/test.ttf", "lines":["مرحبا يا صديقي","هذه لوحة بسيطة"],
         "width":720,"height":400,"margin_px":32,"line_gap_px":12,
         "min_font_px":22,"max_font_px":70,"color":"#FFFFFFFF"}
    d.update(kwargs)
    return d

class InputTests(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(validate(doc())["font"], "fonts/test.ttf")

    def test_no_controls(self):
        for line in ("مرحبا\u202e", "مرحبا\nهنا", "مرحبا\x00", "مرحبا\u2028"):
            with self.assertRaises(ValueError): validate(doc(lines=[line]))

    def test_arabic_required(self):
        with self.assertRaises(ValueError): validate(doc(lines=["English only"]))

    def test_invalid_paths(self):
        for path in ("/etc/a.ttf", "../font.ttf", "fonts/.hidden.ttf", "font.otc", "fonts//file.ttf"):
            with self.assertRaises(ValueError): validate(doc(font=path))

    def test_unsafe_dimensions(self):
        for kw in ({"width":4096,"height":4096}, {"margin_px":400}, {"width":True},
                   {"min_font_px":80,"max_font_px":70}, {"color":"#FFFFFF00"}):
            with self.assertRaises(ValueError): validate(doc(**kw))

    def test_text_limits(self):
        with self.assertRaises(ValueError): validate(doc(lines=["مرحبا"]*9))
        with self.assertRaises(ValueError): validate(doc(lines=["م"*141]))

    def test_parse_cap_and_duplicates(self):
        with self.assertRaises(ValueError): parse(b" "*(MAX_INPUT+1))
        with self.assertRaises(ValueError): parse(b'{"font":"x","font":"y"}')
        self.assertEqual(parse(json.dumps(doc()).encode()), doc())

    def test_missing_raqm(self):
        try:
            import PIL.features
        except ImportError:
            self.skipTest("Pillow unavailable")
        with patch("PIL.features.check", return_value=False):
            with self.assertRaises(ValueError): pillow_support()

class RenderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            pillow_support()
        except ValueError:
            raise unittest.SkipTest("Pillow/RAQM unavailable")
        if not TEST_FONT.is_file():
            raise unittest.SkipTest("explicit local test font unavailable")
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.previous = os.getcwd()
        os.chdir(self.temp.name)
        Path("fonts").mkdir()
        shutil.copyfile(TEST_FONT, "fonts/test.ttf")
    def tearDown(self):
        os.chdir(self.previous)
        self.temp.cleanup()

    def test_real_png_alpha_and_margin(self):
        from PIL import Image
        png, size = render(doc())
        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
        with Image.open(io.BytesIO(png)) as im:
            self.assertEqual(im.mode, "RGBA")
            self.assertEqual(im.size, (720,400))
            l,t,r,b = im.getchannel("A").getbbox()
            self.assertTrue(l>=32 and t>=32 and r<=688 and b<=368)
            self.assertEqual(im.getpixel((0,0)), (0,0,0,0))
        self.assertTrue(22<=size<=70)

    def test_cli_png_only_success_and_empty_failure(self):
        for payload, success in ((doc(), True), (doc(font="missing.ttf"), False)):
            result = subprocess.run([sys.executable, str(SCRIPT)], input=json.dumps(payload).encode(), capture_output=True, timeout=10)
            if success:
                self.assertEqual(result.returncode, 0)
                self.assertTrue(result.stdout.startswith(b"\x89PNG\r\n\x1a\n"))
            else:
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, b"")

    def test_font_fit_changes_size(self):
        _, size = render(doc(lines=["مرحبا يا صديقي هذه لوحة بسيطة"],width=320,height=150,margin_px=10,min_font_px=8))
        self.assertLess(size, 70)

    def test_no_fit(self):
        with self.assertRaises(ValueError):
            render(doc(width=64,height=64,margin_px=10,min_font_px=70,max_font_px=70))

    def test_symlink_file_and_directory(self):
        os.symlink("test.ttf", "fonts/link.ttf")
        os.symlink("fonts", "linkdir")
        for path in ("fonts/link.ttf","linkdir/test.ttf"):
            with self.assertRaises(OSError): load_font_file(path)

    def test_fifo_rejected(self):
        os.mkfifo("fonts/fifo.ttf")
        with self.assertRaises(ValueError): load_font_file("fonts/fifo.ttf")

    def test_nonfont_rejected(self):
        Path("fonts/bad.ttf").write_bytes(b"not a font")
        with self.assertRaises(ValueError): load_font_file("fonts/bad.ttf")

if __name__ == "__main__":
    unittest.main()
