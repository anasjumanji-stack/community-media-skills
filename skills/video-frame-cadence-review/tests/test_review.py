"""Synthetic presentation timing clips; no original user footage."""
from fractions import Fraction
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

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "review.py"
spec = importlib.util.spec_from_file_location("cadence_review", SCRIPT)
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)
HAVE_MEDIA = shutil.which("ffmpeg") and shutil.which("ffprobe") and os.name == "posix"


def meta(n=5, base="1/1000"):
    return {"time_base": base, "declared_frame_count": n, "duration_seconds": .5,
            "width": 64, "height": 48, "stream_index": 0,
            "metadata_r_frame_rate": "10/1", "metadata_avg_frame_rate": "10/1"}


class AnalysisTests(unittest.TestCase):
    def test_rational_cfr(self):
        code, r = review.analyze([0, 1001, 2002, 3003], meta(4, "1/30000"),
                                 Fraction(30000, 1001), Fraction(0))
        self.assertEqual(code, 0, r)
        self.assertAlmostEqual(r["observed_presentation_fps"], 30000 / 1001)
        self.assertEqual(r["issue_counts"]["irregular_positive_interval"], 0)

    def test_missing_no_bridge_and_duplicates_nonmonotonic_unsorted(self):
        code, r = review.analyze([0, 100, None, 300, 250, 100], meta(6),
                                 Fraction(10), Fraction(0))
        self.assertEqual(code, 1)
        self.assertEqual(r["issue_counts"]["missing_pts"], 1)
        self.assertEqual(r["issue_counts"]["duplicate_pts"], 1)
        self.assertEqual(r["issue_counts"]["nonmonotonic_adjacent_pts"], 2)
        self.assertEqual(r["issue_counts"]["irregular_positive_interval"], 0)
        self.assertEqual(r["positive_adjacent_interval_count"], 1)
        self.assertIsNone(r["observed_presentation_fps"])
        self.assertIsNone(r["first_last_pts_samples"][3]["delta_from_previous_ms"])

    def test_long_short_exact_tolerance(self):
        pts = [0, 95, 200, 290, 400]
        code, r = review.analyze(pts, meta(), Fraction(10), Fraction(5))
        self.assertEqual(code, 1)
        self.assertEqual(r["issue_counts"]["short_interval"], 1)
        self.assertEqual(r["issue_counts"]["long_interval"], 1)
        self.assertEqual(r["issue_counts"]["irregular_positive_interval"], 2)
        self.assertEqual(r["observed_presentation_fps"], 10)

    def test_issue_listing_bounded_counts_complete(self):
        pts = [0] * 300
        code, r = review.analyze(pts, meta(300), Fraction(10), Fraction(0))
        self.assertEqual(code, 1)
        self.assertEqual(r["issue_counts"]["duplicate_pts"], 299)
        self.assertEqual(len(r["issues"]), 200)
        self.assertEqual(r["omitted_issue_entries"], 99)
        self.assertIn("insufficient_positive_intervals", r["flags"])

    def test_metadata_count_mismatch_reported(self):
        code, r = review.analyze([0, 100], meta(3), Fraction(10), Fraction(0))
        self.assertEqual(code, 1)
        self.assertIn("declared_frame_count_differs", r["flags"])

    def test_parse_missing_does_not_use_best_effort(self):
        pts = review.parse_frames(b'{"frames":[{"pts":0},{"best_effort_timestamp":100},{"pts":"200"}]}')
        self.assertEqual(pts, [0, None, 200])
        for raw in (b'{}', b'{"frames":[]}', b'{"frames":[{"pts":true}]}'):
            with self.subTest(raw=raw), self.assertRaises(review.ReviewError):
                review.parse_frames(raw)

    def test_bounds_and_invalid_thresholds(self):
        with mock.patch.object(review, "MAX_FRAMES", 2):
            with self.assertRaises(review.ReviewError):
                review.parse_frames(b'{"frames":[{"pts":0},{"pts":1},{"pts":2}]}')
        for fps, tolerance in (("0", "1"), ("30000/0", "1"), ("241", "1"),
                               ("10", "-1"), ("10", "nan"), ("10", "1001")):
            with self.subTest(fps=fps, tolerance=tolerance), self.assertRaises(review.ReviewError):
                review.thresholds(fps, tolerance)

    def test_missing_ffprobe_fails_unavailable(self):
        with mock.patch.object(review.shutil, "which", return_value=None):
            code, r = review.review(".", "unknown.mp4", "10", "1")
        self.assertEqual(code, 2)
        self.assertEqual(r["status"], "unavailable")


@unittest.skipUnless(os.name == "posix", "safe POSIX descriptors required")
class LocalPathTests(unittest.TestCase):
    def test_unsafe_paths_and_oversized_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p = root / "normal.mp4"
            p.write_bytes(b"fixture")
            (root / "link.mp4").symlink_to(p)
            os.mkfifo(root / "pipe.mp4")
            for name in ("link.mp4", "pipe.mp4", "../normal.mp4", str(p), ".hidden.mp4"):
                with self.subTest(name=name), self.assertRaises(review.ReviewError):
                    review.open_video(root, name)
            with (root / "large.mp4").open("wb") as out:
                out.truncate(review.MAX_FILE + 1)
            with self.assertRaises(review.ReviewError):
                review.open_video(root, "large.mp4")

    def test_subprocess_output_capped_and_stderr_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "test.mp4"
            p.write_bytes(b"x")
            fd = os.open(p, os.O_RDONLY)
            try:
                with self.assertRaises(review.ReviewError) as raised:
                    review.bounded_local([sys.executable, "-c", "print('x'*10000)"], fd, 100, 3)
                self.assertEqual(raised.exception.reason, "ffprobe_output_limit_exceeded")
                with self.assertRaises(review.ReviewError) as raised:
                    review.bounded_local([sys.executable, "-c", "import sys;sys.stderr.write('error')"], fd, 100, 3)
                self.assertEqual(raised.exception.reason, "ffprobe_reported_error")
            finally:
                os.close(fd)


@unittest.skipUnless(HAVE_MEDIA, "already installed FFmpeg and FFprobe required")
class SyntheticMediaTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def video(self, name, vfr=False):
        p = self.root / name
        args = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "lavfi",
                "-i", "color=c=blue:s=64x48:r=10:d=1"]
        if vfr:
            args += ["-vf", "setpts=if(lt(N\\,5)\\,N\\,N+3)",
                     "-fps_mode", "vfr"]
        args += ["-c:v", "libx264", "-threads", "1", "-pix_fmt", "yuv420p", str(p)]
        subprocess.run(args, check=True, timeout=15)
        return p

    def test_actual_constant_cadence_unchanged_input_even_static_images(self):
        p = self.video("cfr.mp4")
        before = p.read_bytes()
        code, r = review.review(self.root, p.name, "10", "0")
        self.assertEqual(code, 0, r)
        self.assertEqual(r["decoded_frame_entries"], 10)
        self.assertEqual(r["observed_presentation_fps"], 10)
        self.assertEqual(r["positive_interval_ms"]["median"], 100)
        self.assertEqual(r["issue_counts"]["duplicate_pts"], 0)
        self.assertEqual(p.read_bytes(), before)

    def test_actual_irregular_gap(self):
        p = self.video("vfr.mp4", True)
        code, r = review.review(self.root, p.name, "10", "0.5")
        self.assertEqual(code, 1, r)
        actual = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_frames", "-show_entries", "frame=pts", "-of", "json", str(p)]))["frames"]
        self.assertEqual(r["decoded_frame_entries"], len(actual))
        self.assertGreaterEqual(len(actual), 8)
        self.assertGreaterEqual(r["issue_counts"]["long_interval"], 1)
        self.assertGreater(r["positive_interval_ms"]["maximum"], 100.5)

    def test_corrupt_input_fails(self):
        (self.root / "bad.mp4").write_bytes(b"not MP4")
        code, r = review.review(self.root, "bad.mp4", "10", "1")
        self.assertEqual(code, 2, r)
        self.assertEqual(r["status"], "invalid")

    def test_cli_json_only(self):
        p = self.video("one.mp4")
        r = subprocess.run([sys.executable, str(SCRIPT), "--root", str(self.root),
                            "--video", p.name, "--expected-fps", "10", "--tolerance-ms", "0"],
                           stdout=subprocess.PIPE, check=False, timeout=20)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(json.loads(r.stdout)["decoded_frame_entries"], 10)


if __name__ == "__main__":
    unittest.main()
