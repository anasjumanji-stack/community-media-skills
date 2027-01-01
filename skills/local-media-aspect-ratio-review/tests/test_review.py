"""Synthetic local colors/metadata only, no original or public media."""
from fractions import Fraction
import json
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "review.py"
spec = importlib.util.spec_from_file_location("aspect_review", SCRIPT)
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)
HAVE_MEDIA = shutil.which("ffmpeg") and shutil.which("ffprobe") and os.name == "posix"


def stream(sar="1:1", dar="16:9"):
    return {"width": 160, "height": 90, "coded_width": 160, "coded_height": 96,
            "sample_aspect_ratio": sar, "display_aspect_ratio": dar}


def matrix(a=0, b=-65536, c=65536, d=0, u=0, v=0, w=1073741824):
    return f"\n00000000: {a} {b} {u}\n00000001: {c} {d} {v}\n00000002: 0 0 {w}\n"


def analyze(s, target=Fraction(16, 9), tol=Fraction(0)):
    return review.analyze(s, 1.0, target, tol)


class MetadataTests(unittest.TestCase):
    def test_square_pixels_and_coded_padding_not_used(self):
        code, r = analyze(stream())
        self.assertEqual(code, 0, r)
        self.assertEqual(r["computed_oriented_display_aspect_ratio"], "16:9")
        self.assertEqual(r["raster"]["coded_height"], 96)
        self.assertEqual(r["rotation"]["source"], "not_reported")

    def test_non_square_pixels_and_mismatch_from_raster_assumption(self):
        code, r = analyze(stream("1:2", "8:9"), Fraction(8, 9))
        self.assertEqual(code, 0, r)
        self.assertEqual(r["raster"]["raster_ratio"], "16:9")
        self.assertEqual(r["computed_oriented_display_aspect_ratio"], "8:9")
        code, r = analyze(stream("1:2", "8:9"))
        self.assertEqual(code, 1)
        self.assertIn("oriented_display_ratio_outside_tolerance", r["flags"])

    def test_missing_sar_not_assumed_square(self):
        code, r = analyze(stream("0:1", "16:9"))
        self.assertEqual(code, 1)
        self.assertIsNone(r["sample_aspect_ratio"])
        self.assertIsNone(r["computed_oriented_display_aspect_ratio"])
        self.assertIn("sample_aspect_ratio_missing_or_invalid", r["flags"])

    def test_declared_dar_conflict_is_review(self):
        code, r = analyze(stream("1:1", "4:3"))
        self.assertEqual(code, 1)
        self.assertIn("declared_display_ratio_conflicts_with_raster_and_sar", r["flags"])

    def test_rotation_matrix_90_and_180(self):
        s = stream()
        s["side_data_list"] = [{"side_data_type": "Display Matrix", "rotation": 90,
                                "displaymatrix": matrix()}]
        code, r = analyze(s, Fraction(9, 16))
        self.assertEqual(code, 0, r)
        self.assertTrue(r["rotation"]["axis_swap"])
        self.assertEqual(r["rotation"]["source"], "display_matrix")
        self.assertEqual(r["rotation"]["rotation_degrees_mod_360"], 90.0)
        s["side_data_list"] = [{"side_data_type": "Display Matrix", "rotation": -180,
                                "displaymatrix": matrix(-65536, 0, 0, -65536)}]
        code, r = analyze(s)
        self.assertEqual(code, 0, r)
        self.assertFalse(r["rotation"]["axis_swap"])

    def test_legacy_rotation_and_conflict(self):
        s = stream()
        s["tags"] = {"rotate": "-90"}
        code, r = analyze(s, Fraction(9, 16))
        self.assertEqual(code, 0, r)
        self.assertEqual(r["rotation"]["rotation_degrees_mod_360"], 270)
        s["side_data_list"] = [{"side_data_type": "Display Matrix", "rotation": 90,
                                "displaymatrix": matrix()}]
        code, r = analyze(s, Fraction(9, 16))
        self.assertEqual(code, 1)
        self.assertIn("rotation_metadata_conflict", r["flags"])
        self.assertIsNone(r["computed_oriented_display_aspect_ratio"])

    def test_matrix_numeric_conflict_same_axis_swap(self):
        s = stream()
        s["side_data_list"] = [{"side_data_type": "Display Matrix", "rotation": -90,
                                "displaymatrix": matrix()}]
        code, r = analyze(s, Fraction(9, 16))
        self.assertEqual(code, 1)
        self.assertIn("rotation_matrix_angle_conflict", r["flags"])

    def test_nonright_rotation_and_reflected_scale_perspective_rejected(self):
        cases = [(45, matrix(46341, -46341, 46341, 46341)),
                 (0, matrix(-65536, 0, 0, 65536)),
                 (0, matrix(131072, 0, 0, 65536)),
                 (0, matrix(65536, 0, 0, 65536, u=10))]
        for angle, m in cases:
            with self.subTest(angle=angle, m=m):
                s = stream()
                s["side_data_list"] = [{"side_data_type": "Display Matrix", "rotation": angle,
                                        "displaymatrix": m}]
                code, r = analyze(s)
                self.assertEqual(code, 1)
                self.assertIsNone(r["computed_oriented_display_aspect_ratio"])

    def test_matrix_without_angle_is_recognized(self):
        s = stream()
        s["side_data_list"] = [{"side_data_type": "Display Matrix", "displaymatrix": matrix()}]
        code, r = analyze(s, Fraction(9, 16))
        self.assertEqual(code, 0, r)
        self.assertTrue(r["rotation"]["axis_swap"])

    def test_relative_percent_tolerance(self):
        target = Fraction(160, 91)
        code, r = analyze(stream(), target, Fraction(2))
        self.assertEqual(code, 0)
        self.assertAlmostEqual(r["relative_error_percent"], 100 / 90)
        code, r = analyze(stream(), target, Fraction(1))
        self.assertEqual(code, 1)

    def test_invalid_explicit_parameters(self):
        for target, tolerance in (("auto", "1"), ("0:9", "1"), ("9:16", "nan"),
                                  ("9:16", "-1"), ("9:16", "101")):
            with self.subTest(target=target, tolerance=tolerance), self.assertRaises(review.ReviewError):
                review.parameters(target, tolerance)

    def test_missing_ffprobe(self):
        with mock.patch.object(review.shutil, "which", return_value=None):
            code, r = review.review(".", "x.mp4", "9:16", "1")
        self.assertEqual(code, 2)
        self.assertEqual(r["status"], "unavailable")

    @unittest.skipUnless(os.name == "posix", "safe POSIX descriptors required")
    def test_safe_paths_and_size(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p = root / "normal.mp4"
            p.write_bytes(b"x")
            (root / "link.mp4").symlink_to(p)
            os.mkfifo(root / "pipe.mp4")
            with (root / "large.mp4").open("wb") as out:
                out.truncate(review.MAX_FILE + 1)
            for name in ("link.mp4", "pipe.mp4", "large.mp4", "../normal.mp4",
                         str(p), ".hidden.mp4"):
                with self.subTest(name=name), self.assertRaises(review.ReviewError):
                    review.open_video(root, name)


@unittest.skipUnless(HAVE_MEDIA, "already installed FFmpeg and FFprobe required")
class SyntheticMediaTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def video(self, name, sar="1"):
        p = self.root / name
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "lavfi",
                        "-i", "color=c=black:s=160x90:r=10:d=1", "-vf", f"setsar={sar}",
                        "-c:v", "libx264", "-threads", "1", "-pix_fmt", "yuv420p", str(p)],
                       check=True, timeout=15)
        return p

    def test_actual_non_square_sar(self):
        p = self.video("sar.mp4", "1/2")
        before = p.read_bytes()
        code, r = review.review(self.root, p.name, "8:9", "0")
        self.assertEqual(code, 0, r)
        self.assertEqual(r["sample_aspect_ratio"], "1:2")
        self.assertEqual(r["computed_oriented_display_aspect_ratio"], "8:9")
        self.assertEqual(p.read_bytes(), before)

    def test_actual_rotation_side_data(self):
        a = self.video("base.mp4")
        b = self.root / "rotated.mp4"
        result = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-display_rotation:v:0", "90",
                                 "-i", str(a), "-c", "copy", str(b)],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False, timeout=15)
        if result.returncode:
            self.skipTest("installed FFmpeg lacks display_rotation fixture option")
        code, r = review.review(self.root, b.name, "9:16", "0")
        self.assertEqual(code, 0, r)
        self.assertEqual(r["declared_unrotated_display_aspect_ratio"], "16:9")
        self.assertEqual(r["computed_oriented_display_aspect_ratio"], "9:16")
        self.assertTrue(r["rotation"]["axis_swap"])

    def test_corrupt_and_cli_actual_mismatch(self):
        (self.root / "bad.mp4").write_bytes(b"not MP4")
        code, r = review.review(self.root, "bad.mp4", "9:16", "1")
        self.assertEqual(code, 2, r)
        p = self.video("landscape.mp4")
        r = subprocess.run([sys.executable, str(SCRIPT), "--root", str(self.root),
                            "--video", p.name, "--expected-ratio", "9:16", "--tolerance-percent", "1"],
                           stdout=subprocess.PIPE, check=False, timeout=20)
        self.assertEqual(r.returncode, 1)
        self.assertIn("oriented_display_ratio_outside_tolerance", json.loads(r.stdout)["flags"])


if __name__ == "__main__":
    unittest.main()
