"""Synthetic stationary tone/silence clips, not music or user recordings."""
from decimal import Decimal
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
spec = importlib.util.spec_from_file_location("video_loudness", SCRIPT)
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)
HAVE_MEDIA = shutil.which("ffmpeg") and shutil.which("ffprobe") and os.name == "posix"

LOG = b"""[Parsed_ebur128_0 @ 0x1234] Summary:

  Integrated loudness:
    I:         -21.8 LUFS
    Threshold: -31.8 LUFS

  True peak:
    Peak:      -16.1 dBFS
[out#0/null @ 0x123] video:0KiB audio:188KiB
"""
PROGRESS = b"out_time_us=2000000\nprogress=end\n"


class ParserTests(unittest.TestCase):
    def test_actual_summary_values_and_completion(self):
        self.assertEqual(review.parse_summary(LOG, PROGRESS),
                         (Decimal("-21.8"), Decimal("-16.1"), 2.0))

    def test_absence_or_ambiguity_fails(self):
        for log, progress in [(b"missing", PROGRESS), (LOG + LOG, PROGRESS),
                              (LOG.replace(b"True peak:", b"Sample peak:"), PROGRESS),
                              (LOG, b"out_time_us=2000000\nprogress=continue\n"),
                              (LOG, b"out_time_us=N/A\nprogress=end\n")]:
            with self.subTest(log=log), self.assertRaises(review.ReviewError):
                review.parse_summary(log, progress)

    def test_gate_floor_and_nonfinite_peak_review(self):
        quiet = LOG.replace(b"-21.8", b"-70.0").replace(b"-16.1", b"-inf")
        integrated, peak, seconds = review.parse_summary(quiet, PROGRESS)
        code, r = review.screen(integrated, peak, seconds,
                                {"declared_audio_duration_seconds": 2},
                                Decimal("-70"), Decimal("0"), Decimal("0"))
        self.assertEqual(code, 1)
        self.assertIn("integrated_measurement_inconclusive_at_gate_floor_or_nonfinite", r["flags"])
        self.assertIn("true_peak_nonfinite_or_quiet", r["flags"])

    def test_threshold_exact_equality_and_flags(self):
        code, r = review.screen(Decimal("-21.8"), Decimal("-16.1"), 2,
                                {"declared_audio_duration_seconds": 2},
                                Decimal("-21.8"), Decimal("-21.8"), Decimal("-16.1"))
        self.assertEqual(code, 0)
        code, r = review.screen(Decimal("-21.7"), Decimal("-16.0"), 3,
                                {"declared_audio_duration_seconds": 2},
                                Decimal("-21.8"), Decimal("-21.8"), Decimal("-16.1"))
        self.assertEqual(code, 1)
        self.assertIn("integrated_above_maximum", r["flags"])
        self.assertIn("estimated_true_peak_above_limit", r["flags"])
        self.assertIn("decoded_output_time_differs_from_declared_duration", r["flags"])

    def test_invalid_thresholds(self):
        for args in [("-60.0", "-65", "-1"), ("-70.1", "-10", "-1"), ("-20.01", "-10", "-1"),
                     ("nan", "-10", "-1"), ("-40", "-10", "7")]:
            with self.subTest(args=args), self.assertRaises(review.ReviewError):
                review.thresholds(*args)

    def test_missing_filter_fails_unavailable(self):
        with mock.patch.object(review, "bounded_local",
                               return_value=(1, b"", b"No such filter: 'ebur128'")):
            with self.assertRaises(review.ReviewError) as raised:
                review.measure("synthetic", 1, "synthetic", 0)
        self.assertEqual(raised.exception.reason, "ebur128_filter_unavailable")
        self.assertTrue(raised.exception.unavailable)

    def test_missing_tools_unavailable(self):
        with mock.patch.object(review.shutil, "which", return_value=None):
            code, r = review.review(".", "x.mp4", "-40", "-10", "-1")
        self.assertEqual(code, 2)
        self.assertEqual(r["status"], "unavailable")

    @unittest.skipUnless(os.name == "posix", "safe local descriptors required")
    def test_path_and_output_bounds(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p = root / "normal.mp4"
            p.write_bytes(b"x")
            (root / "link.mp4").symlink_to(p)
            os.mkfifo(root / "fifo.mp4")
            with (root / "large.mp4").open("wb") as f:
                f.truncate(review.MAX_FILE + 1)
            for name in ("link.mp4", "fifo.mp4", "../normal.mp4", str(p), "large.mp4", ".hidden.mp4"):
                with self.subTest(name=name), self.assertRaises(review.ReviewError):
                    review.open_video(root, name)
            fd = os.open(p, os.O_RDONLY)
            try:
                with self.assertRaises(review.ReviewError) as raised:
                    review.bounded_local([sys.executable, "-c", "import sys;sys.stderr.write('x'*10000)"],
                                         fd, 100, 100, 3)
                self.assertEqual(raised.exception.reason, "local_measurement_output_limit")
            finally:
                os.close(fd)


@unittest.skipUnless(HAVE_MEDIA, "already installed FFmpeg and FFprobe required")
class SyntheticMediaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        r = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, check=False, timeout=10)
        if b"ebur128" not in r.stdout + r.stderr:
            raise unittest.SkipTest("existing FFmpeg ebur128 unavailable")

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def tone(self, name, quiet=False, multi=False, no_audio=False):
        p = self.root / name
        args = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "lavfi",
                "-i", "color=c=black:s=64x48:r=10:d=2"]
        if not no_audio:
            args += ["-f", "lavfi", "-i",
                     "sine=frequency=440:sample_rate=48000:duration=2" + (",volume=0.00001" if quiet else "")]
        if multi:
            args += ["-map", "0:v:0", "-map", "1:a:0", "-map", "1:a:0"]
        args += ["-c:v", "libx264", "-threads", "1", "-pix_fmt", "yuv420p"]
        if not no_audio:
            args += ["-c:a", "aac", "-shortest"]
        args += [str(p)]
        subprocess.run(args, check=True, timeout=15)
        return p

    def run_review(self, p, lo="-40", hi="-10", peak="-1"):
        return review.review(self.root, p.name, lo, hi, peak)

    def test_actual_stationary_tone_measurement_and_no_source_write(self):
        p = self.tone("tone.mp4")
        before = p.read_bytes()
        files = set(self.root.iterdir())
        code, r = self.run_review(p)
        self.assertEqual(code, 0, r)
        m = r["measurement"]
        self.assertTrue(-30 < m["integrated_lufs_reported"] < -10)
        self.assertTrue(-25 < m["ffmpeg_estimated_true_peak_dbfs_reported"] < -5)
        self.assertTrue(m["integrated_measurement_above_gate_floor"])
        self.assertTrue(1.8 < r["decoded_output_time_seconds"] < 2.2)
        self.assertEqual(p.read_bytes(), before)
        self.assertEqual(set(self.root.iterdir()), files)

    def test_actual_peak_limit_flag(self):
        p = self.tone("peak.mp4")
        code, r = self.run_review(p, peak="-40")
        self.assertEqual(code, 1, r)
        self.assertIn("estimated_true_peak_above_limit", r["flags"])

    def test_actual_quiet_tone_gate_floor(self):
        p = self.tone("quiet.mp4", quiet=True)
        code, r = self.run_review(p)
        self.assertEqual(code, 1, r)
        self.assertIn("integrated_measurement_inconclusive_at_gate_floor_or_nonfinite", r["flags"])

    def test_ambiguous_or_missing_audio(self):
        for name, multi, no_audio in (("multi.mp4", True, False), ("silent.mp4", False, True)):
            with self.subTest(name=name):
                p = self.tone(name, multi=multi, no_audio=no_audio)
                code, r = self.run_review(p)
                self.assertEqual(code, 2, r)
                self.assertEqual(r["reason"], "ambiguous_or_missing_audio_stream")

    def test_corrupt_input_and_cli(self):
        (self.root / "bad.mp4").write_bytes(b"not mp4")
        code, r = self.run_review(self.root / "bad.mp4")
        self.assertEqual(code, 2)
        p = self.tone("cli.mp4")
        run = subprocess.run([sys.executable, str(SCRIPT), "--root", str(self.root),
                              "--video", p.name, "--min-integrated-lufs", "-40",
                              "--max-integrated-lufs", "-10", "--max-true-peak-dbtp", "-1"],
                             stdout=subprocess.PIPE, check=False, timeout=20)
        self.assertEqual(run.returncode, 0, run.stdout)
        self.assertIn("measurement", json.loads(run.stdout))


if __name__ == "__main__":
    unittest.main()
