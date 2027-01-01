"""Local synthetic colored-frame MP4 tests; no user or protected footage."""
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "make.py"
spec = importlib.util.spec_from_file_location("contact_sheet", SCRIPT)
sheet = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sheet)
try:
    from PIL import Image
    HAVE_PIL = hasattr(Image, "Resampling")
except ImportError:
    HAVE_PIL = False
HAVE_MEDIA = HAVE_PIL and shutil.which("ffmpeg") and shutil.which("ffprobe") and os.name == "posix"


class ValidationTests(unittest.TestCase):
    def test_sample_and_layout_bounds(self):
        for args in [([0], 2, 160, 160), ([0, 0], 2, 160, 160),
                     ([1, 0], 2, 160, 160), ([.5, .5001], 2, 160, 160), ([0, float("nan")], 2, 160, 160),
                     (list(range(21)), 3, 160, 160), ([0, 1], 6, 160, 160),
                     ([0, 1], 2, 481, 160)]:
            with self.subTest(args=args), self.assertRaises(sheet.SheetError):
                sheet.validate(*args)

    def test_missing_tools_fail_closed(self):
        with mock.patch.object(sheet.shutil, "which", return_value=None):
            with self.assertRaises(sheet.SheetError) as raised:
                sheet.make_sheet(".", "x.mp4", [0, 1])
        self.assertTrue(raised.exception.unavailable)
        self.assertEqual(raised.exception.reason, "ffmpeg_or_ffprobe_unavailable")

    def test_missing_pillow_fail_closed(self):
        with mock.patch.object(sheet.shutil, "which", return_value="/synthetic/tool"), mock.patch.dict(sys.modules, {"PIL": None}):
            with self.assertRaises(sheet.SheetError) as raised:
                sheet.make_sheet(".", "x.mp4", [0, 1])
        self.assertTrue(raised.exception.unavailable)
        self.assertEqual(raised.exception.reason, "pillow_unavailable")

    @unittest.skipUnless(os.name == "posix", "safe POSIX descriptors required")
    def test_symlink_fifo_and_traversal_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p = root / "normal.mp4"
            p.write_bytes(b"fixture")
            (root / "link.mp4").symlink_to(p)
            os.mkfifo(root / "fifo.mp4")
            for name in ("link.mp4", "fifo.mp4", "../normal.mp4", str(p), ".hidden.mp4"):
                with self.subTest(name=name), self.assertRaises(sheet.SheetError):
                    sheet.open_video(root, name)

    @unittest.skipUnless(os.name == "posix", "safe POSIX descriptors required")
    def test_over_size_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with (root / "large.mp4").open("wb") as out:
                out.truncate(sheet.MAX_FILE + 1)
            with self.assertRaises(sheet.SheetError) as raised:
                sheet.open_video(root, "large.mp4")
            self.assertEqual(raised.exception.reason, "not_regular_or_size_out_of_bounds")


@unittest.skipUnless(HAVE_MEDIA, "already installed FFmpeg, FFprobe and Pillow required")
class MediaTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def video(self, name="colors.mp4"):
        w, h = 160, 90
        colors = [(230, 10, 20), (10, 230, 20), (20, 10, 230)]
        raw = b"".join(bytes(color) * (w * h) * 4 for color in colors)
        p = self.root / name
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "rawvideo",
                        "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", "4",
                        "-i", "pipe:0", "-c:v", "libx264", "-threads", "1",
                        "-pix_fmt", "yuv420p", str(p)], input=raw, check=True, timeout=15)
        return p

    def test_actual_colors_label_aspect_and_input_unchanged(self):
        p = self.video()
        old = p.read_bytes()
        before = set(self.root.iterdir())
        payload = sheet.make_sheet(self.root, p.name, [.5, 1.5, 2.5], 3, 160, 160)
        self.assertTrue(payload.startswith(b"\x89PNG\r\n\x1a\n"))
        with Image.open(io.BytesIO(payload)) as im:
            self.assertEqual(im.size, (512, 235))
            y = sheet.HEADER_H + sheet.GAP
            for i, channel in enumerate((0, 1, 2)):
                x = sheet.GAP + i * (160 + sheet.GAP)
                center = im.getpixel((x + 80, y + 80))
                self.assertGreater(center[channel], 180, center)
                self.assertTrue(all(v < 60 for j, v in enumerate(center) if j != channel))
                self.assertEqual(im.getpixel((x + 80, y + 5)), (28, 34, 41))
                # Label band contains light text different from the flat background.
                label = im.crop((x, y + 160, x + 160, y + 160 + sheet.LABEL_H))
                self.assertTrue(any(max(label.getpixel((xx, yy))) > 150 for yy in range(label.height) for xx in range(label.width)))
        self.assertEqual(p.read_bytes(), old)
        self.assertEqual(set(self.root.iterdir()), before)

    def test_cli_emits_only_png(self):
        p = self.video()
        cmd = [sys.executable, str(SCRIPT), "--root", str(self.root), "--video", p.name,
               "--times", ".5", "2.5", "--columns", "2", "--cell-width", "160", "--cell-height", "160"]
        r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           check=False, timeout=20)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stderr, b"")
        self.assertTrue(r.stdout.startswith(b"\x89PNG\r\n\x1a\n"))
        with Image.open(io.BytesIO(r.stdout)) as im:
            self.assertEqual(im.size, (344, 235))

    def test_out_of_range_returns_no_partial_png(self):
        p = self.video()
        cmd = [sys.executable, str(SCRIPT), "--root", str(self.root), "--video", p.name,
               "--times", ".5", "3.2"]
        r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           check=False, timeout=20)
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(r.stdout, b"")
        self.assertEqual(json.loads(r.stderr)["reason"], "sample_outside_video_duration")

    def test_corrupt_mp4_fails(self):
        (self.root / "bad.mp4").write_bytes(b"not a video")
        with self.assertRaises(sheet.SheetError) as raised:
            sheet.make_sheet(self.root, "bad.mp4", [.1, .5])
        self.assertEqual(raised.exception.reason, "mp4_probe_failed")

    def test_second_sample_extraction_failure_no_result(self):
        p = self.video()
        original = sheet.extract
        calls = []
        def fail_second(*args, **kwargs):
            calls.append(1)
            if len(calls) == 2:
                raise sheet.SheetError("frame_extraction_failed", requested_seconds=1.5)
            return original(*args, **kwargs)
        with mock.patch.object(sheet, "extract", side_effect=fail_second):
            with self.assertRaises(sheet.SheetError) as raised:
                sheet.make_sheet(self.root, p.name, [.5, 1.5])
        self.assertEqual(raised.exception.requested_seconds, 1.5)


if __name__ == "__main__":
    unittest.main()
