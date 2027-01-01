"""Synthetic local fixtures only: no real destination is visited."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("qrcheck", SCRIPT)
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)
EXPECTED = "https://example.com/reel/synthetic-demo/"
WRONG = "https://example.com/reel/synthetic-demo"
OTHER = "https://example.com/reel/another-synthetic/"
TIMES = (0.5, 1.5, 2.5)

try:
    import cv2
    import numpy as np
    HAVE_CV = hasattr(cv2, "QRCodeEncoder_create") and hasattr(cv2, "QRCodeDetector")
except ImportError:
    HAVE_CV = False

HAVE_MEDIA = HAVE_CV and shutil.which("ffmpeg") and shutil.which("ffprobe") and os.name == "posix"


class ValidationTests(unittest.TestCase):
    def test_exact_url_not_normalized(self):
        self.assertEqual(check.validate_url(EXPECTED), EXPECTED)
        self.assertNotEqual(check.validate_url(WRONG), EXPECTED)

    def test_reject_invalid_or_nonpublic_syntax(self):
        for url in ("file:///etc/passwd", "http://example.com", "https://synthetic-user:synthetic-value" + chr(64) + "example.com/",
                    "https://127.0.0.1/", "https://foo.local/", "https://example.com/a\nb",
                    "https://example.com\\evil", "https://300.2.1.3/"):
            with self.subTest(url=url), self.assertRaises(check.CheckError):
                check.validate_url(url)

    def test_time_checks(self):
        self.assertEqual(check.validate_times(TIMES), TIMES)
        for times in ((.5, .6, 1.0), (1, 0, 2), (0, 1), (0, 1, float("nan")), (-1, 0, 1)):
            with self.subTest(times=times), self.assertRaises(check.CheckError):
                check.validate_times(times)

    def test_missing_local_media_tools_fail_closed(self):
        with mock.patch.object(check.shutil, "which", return_value=None):
            code, report = check.check(".", "x.mp4", EXPECTED, TIMES)
        self.assertEqual(code, 2)
        self.assertEqual(report["status"], "unavailable")
        self.assertEqual(report["frames"], [])

    @unittest.skipUnless(os.name == "posix", "safe POSIX descriptors required")
    def test_path_traversal_symlink_and_nonregular_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p / "normal.mp4").write_bytes(b"fixture")
            (p / "link.mp4").symlink_to(p / "normal.mp4")
            os.mkfifo(p / "fifo.mp4")
            for name in ("../normal.mp4", str(p / "normal.mp4"), "link.mp4", "fifo.mp4", ".hidden.mp4"):
                with self.subTest(name=name), self.assertRaises(check.CheckError):
                    check.open_video(p, name)


@unittest.skipUnless(HAVE_MEDIA, "already installed FFmpeg/FFprobe and OpenCV encoder required")
class GeneratedVideoTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def qr_frame(self, value, side=360):
        matrix = cv2.QRCodeEncoder_create().encode(value)
        matrix = cv2.copyMakeBorder(matrix, 4, 4, 4, 4, cv2.BORDER_CONSTANT, value=255)
        # Nearest-neighbour preserves QR modules; fit at an integer scale then center.
        step = (side - 40) // matrix.shape[0]
        enlarged = cv2.resize(matrix, None, fx=step, fy=step, interpolation=cv2.INTER_NEAREST)
        img = np.full((side, side), 255, np.uint8)
        y = (side - enlarged.shape[0]) // 2
        x = (side - enlarged.shape[1]) // 2
        img[y:y + enlarged.shape[0], x:x + enlarged.shape[1]] = enlarged
        return cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)

    def video(self, name, frame_groups):
        # Fixture-only local temporary MP4, 4 fps for three 1-second groups.
        frames = b"".join(im.tobytes() for frame in frame_groups for im in [frame] * 4)
        argv = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "rawvideo",
                "-pix_fmt", "bgr24", "-s", "360x360", "-r", "4", "-i", "pipe:0",
                "-c:v", "libx264", "-threads", "1", "-pix_fmt", "yuv420p", str(self.root / name)]
        subprocess.run(argv, input=frames, check=True, timeout=20)
        return self.root / name

    def runcheck(self, name, expected=EXPECTED, times=TIMES):
        return check.check(self.root, name, expected, times)

    def test_all_three_match_and_input_unchanged(self):
        p = self.video("pass.mp4", [self.qr_frame(EXPECTED)] * 3)
        old = p.read_bytes()
        code, result = self.runcheck("pass.mp4")
        self.assertEqual(code, 0, result)
        self.assertEqual([e["status"] for e in result["frames"]], ["exact_match"] * 3)
        self.assertEqual(p.read_bytes(), old)

    def test_wrong_middle_frame_and_payload_not_disclosed(self):
        self.video("mixed.mp4", [self.qr_frame(EXPECTED), self.qr_frame(WRONG), self.qr_frame(EXPECTED)])
        code, result = self.runcheck("mixed.mp4")
        self.assertEqual(code, 1, result)
        self.assertEqual([e["status"] for e in result["frames"]],
                         ["exact_match", "payload_mismatch", "exact_match"])
        self.assertNotIn(WRONG, json.dumps(result))

    def test_missing_qr_fails_closed(self):
        blank = np.full((360, 360, 3), 255, np.uint8)
        self.video("blank.mp4", [self.qr_frame(EXPECTED), blank, self.qr_frame(EXPECTED)])
        code, result = self.runcheck("blank.mp4")
        self.assertEqual(code, 1, result)
        self.assertNotEqual(result["frames"][1]["status"], "exact_match")

    def test_multi_code_fails_closed_when_detectable(self):
        frame = np.full((360, 360, 3), 255, np.uint8)
        frame[10:180, 10:180] = self.qr_frame(EXPECTED, side=170)
        frame[180:350, 180:350] = self.qr_frame(OTHER, side=170)
        self.video("multi.mp4", [frame] * 3)
        code, result = self.runcheck("multi.mp4")
        self.assertEqual(code, 1, result)
        self.assertTrue(all(e["status"] == "ambiguous_multiple_qr" for e in result["frames"]), result)

    def test_times_outside_video_fail_before_decoding(self):
        self.video("short.mp4", [self.qr_frame(EXPECTED)] * 3)
        code, result = self.runcheck("short.mp4", times=(.5, 1.5, 3.5))
        self.assertEqual(code, 1)
        self.assertEqual(result["reason"], "sample_outside_video_duration")
        self.assertEqual(result["frames"], [])

    def test_corrupt_mp4_fails(self):
        (self.root / "corrupt.mp4").write_bytes(b"not a video")
        code, result = self.runcheck("corrupt.mp4")
        self.assertEqual(code, 1)
        self.assertEqual(result["reason"], "mp4_probe_failed")


if __name__ == "__main__":
    unittest.main()
