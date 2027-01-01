"""Neutral synthetic color + stationary tone timeline fixtures, no user media."""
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
spec = importlib.util.spec_from_file_location("av_review", SCRIPT)
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)
HAVE_MEDIA = shutil.which("ffmpeg") and shutil.which("ffprobe") and os.name == "posix"
PARAMS = (Fraction(98), Fraction(50), Fraction(50), Fraction(10))


def video_header():
    return {"index": 0, "time_base": "1/1000", "start_pts": 0, "start_time": "0",
            "duration_ts": 1000, "duration": "1", "width": 64, "height": 48}


def audio_header():
    return {"index": 1, "time_base": "1/8000", "start_pts": 0, "start_time": "0",
            "duration_ts": 8000, "duration": "1", "sample_rate": "8000", "channels": 1}


def vf(pts, duration=100):
    return {"stream_index": 0, "media_type": "video", "pts": pts, "duration": duration}


def af(pts, samples=800):
    return {"stream_index": 1, "media_type": "audio", "pts": pts, "nb_samples": samples}


def fixture():
    return {"container_duration_seconds": 1.0, "video": video_header(), "audio": audio_header()},            [vf(i*100) for i in range(10)], [af(i*800) for i in range(10)]


class IntervalTests(unittest.TestCase):
    def test_exact_aligned_timelines(self):
        m, v, a = fixture()
        code, r = review.analyze(m, v, a, *PARAMS)
        self.assertEqual(code, 0, r)
        self.assertEqual(r["observed_interval_comparison"]["covered_overlap_percent_of_longer_span"], 100)
        self.assertEqual(r["observed_interval_comparison"]["audio_minus_video_start_ms"], 0)
        self.assertEqual(r["observed_interval_comparison"]["audio_minus_video_end_ms"], 0)

    def test_signed_offsets_and_coverage(self):
        m, v, a = fixture()
        a = [af(i*800 + 1600) for i in range(10)]
        code, r = review.analyze(m, v, a, *PARAMS)
        self.assertEqual(code, 1)
        c = r["observed_interval_comparison"]
        self.assertEqual(c["audio_minus_video_start_ms"], 200)
        self.assertEqual(c["audio_minus_video_end_ms"], 200)
        self.assertEqual(c["covered_overlap_seconds"], .8)
        self.assertIn("audio_video_start_delta_above_limit", c["flags"])
        self.assertIn("observed_overlap_below_minimum", c["flags"])

    def test_gap_not_counted_as_coverage(self):
        m, v, a = fixture()
        a.pop(5)
        code, r = review.analyze(m, v, a, *PARAMS)
        self.assertEqual(code, 1)
        c = r["observed_interval_comparison"]
        self.assertEqual(c["span_overlap_seconds"], 1)
        self.assertEqual(c["covered_overlap_seconds"], .9)
        self.assertEqual(c["covered_overlap_percent_of_longer_span"], 90)
        self.assertEqual(r["audio"]["observed"]["issue_counts"]["presentation_gap"], 1)

    def test_missing_pts_does_not_invent_overlap(self):
        m, v, a = fixture()
        del v[3]["pts"]
        code, r = review.analyze(m, v, a, *PARAMS)
        self.assertEqual(code, 1)
        self.assertFalse(r["observed_interval_comparison"]["resolved"])
        self.assertEqual(r["video"]["observed"]["issue_counts"]["missing_or_invalid_frame_pts"], 1)

    def test_missing_video_duration_and_packet_fallback(self):
        m, v, a = fixture()
        del v[4]["duration"]
        v[4]["pkt_duration"] = 100
        code, r = review.analyze(m, v, a, *PARAMS)
        self.assertEqual(code, 0, r)
        del v[4]["pkt_duration"]
        code, r = review.analyze(m, v, a, *PARAMS)
        self.assertEqual(code, 1)
        self.assertEqual(r["video"]["observed"]["issue_counts"]["missing_or_invalid_video_frame_duration"], 1)

    def test_missing_header_flag_actual_not_invented(self):
        m, v, a = fixture()
        del m["audio"]["start_time"]
        code, r = review.analyze(m, v, a, *PARAMS)
        self.assertEqual(code, 1)
        self.assertIn("header_start_time_missing_or_invalid", r["audio"]["header"]["flags"])
        self.assertEqual(r["observed_interval_comparison"]["covered_overlap_percent_of_longer_span"], 100)

    def test_conflicting_header_timebase_and_rational_bounds(self):
        m, v, a = fixture()
        m["audio"]["start_time"] = "0.2"
        code, r = review.analyze(m, v, a, *PARAMS)
        self.assertEqual(code, 1)
        self.assertIn("header_start_pts_decimal_conflict", r["audio"]["header"]["flags"])
        self.assertIsNone(review.fraction_field("1e999999999"))

    def test_audio_sample_duration_conflict(self):
        m, v, a = fixture()
        a[4]["duration"] = 200
        code, r = review.analyze(m, v, a, *PARAMS)
        self.assertEqual(code, 1)
        self.assertEqual(r["audio"]["observed"]["issue_counts"]["decoded_samples_vs_reported_duration_disagree"], 1)

    def test_duplicate_decrease_and_overlap(self):
        m, v, a = fixture()
        v[4]["pts"] = v[3]["pts"]
        v[5]["pts"] = v[3]["pts"] - 50
        code, r = review.analyze(m, v, a, *PARAMS)
        self.assertEqual(code, 1)
        issues = r["video"]["observed"]["issue_counts"]
        self.assertIn("duplicate_adjacent_pts", issues)
        self.assertIn("nonmonotonic_adjacent_pts", issues)
        self.assertIn("presentation_overlap", issues)

    def test_invalid_thresholds(self):
        for values in (("101", "50", "50", "10"), ("99", "-1", "50", "10"),
                       ("99", "50", "50", "1001"), ("nan", "50", "50", "10")):
            with self.subTest(values=values), self.assertRaises(review.ReviewError):
                review.alignment_thresholds(*values)

    def test_missing_ffprobe(self):
        with mock.patch.object(review.shutil, "which", return_value=None):
            code, r = review.review(".", "x.mp4", "99", "50", "50", "10")
        self.assertEqual(code, 2)
        self.assertEqual(r["status"], "unavailable")

    @unittest.skipUnless(os.name == "posix", "safe POSIX descriptors required")
    def test_unsafe_path_and_size(self):
        with tempfile.TemporaryDirectory() as path:
            root = Path(path)
            p = root / "normal.mp4"
            p.write_bytes(b"x")
            (root / "link.mp4").symlink_to(p)
            os.mkfifo(root / "pipe.mp4")
            with (root / "large.mp4").open("wb") as out:
                out.truncate(review.MAX_FILE + 1)
            for name in ("link.mp4", "pipe.mp4", "large.mp4", "../normal.mp4", str(p), ".hidden.mp4"):
                with self.subTest(name=name), self.assertRaises(review.ReviewError):
                    review.open_video(root, name)


@unittest.skipUnless(HAVE_MEDIA, "existing FFmpeg and FFprobe required")
class SyntheticMediaTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def mux(self, name, offset=False, no_audio=False):
        p = self.root / name
        args = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "lavfi",
                "-i", "color=c=black:s=64x48:r=10:d=2"]
        if not no_audio:
            if offset:
                args += ["-itsoffset", "0.25"]
            args += ["-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=2"]
        args += ["-c:v", "libx264", "-threads", "1", "-pix_fmt", "yuv420p"]
        if not no_audio:
            args += ["-c:a", "aac"]
        args += [str(p)]
        subprocess.run(args, check=True, timeout=15)
        return p

    def run_review(self, name):
        return review.review(self.root, name, "98", "50", "50", "10")

    def test_actual_aligned_mux_and_input_unchanged(self):
        p = self.mux("aligned.mp4")
        old = p.read_bytes()
        code, r = self.run_review(p.name)
        self.assertEqual(code, 0, r)
        self.assertGreater(r["observed_interval_comparison"]["covered_overlap_percent_of_longer_span"], 98)
        self.assertEqual(r["video"]["observed"]["decoded_frame_entries"], 20)
        self.assertGreater(r["audio"]["observed"]["decoded_frame_entries"], 50)
        self.assertEqual(p.read_bytes(), old)

    def test_actual_offset_mux_flags(self):
        p = self.mux("offset.mp4", offset=True)
        code, r = self.run_review(p.name)
        self.assertEqual(code, 1, r)
        c = r["observed_interval_comparison"]
        self.assertGreater(c["audio_minus_video_start_ms"], 100)
        self.assertIn("audio_video_start_delta_above_limit", c["flags"])

    def test_missing_audio_and_corrupt(self):
        self.mux("videoonly.mp4", no_audio=True)
        code, r = self.run_review("videoonly.mp4")
        self.assertEqual(code, 2)
        self.assertEqual(r["reason"], "ambiguous_or_missing_audio_video_stream")
        (self.root / "bad.mp4").write_bytes(b"not MP4")
        code, r = self.run_review("bad.mp4")
        self.assertEqual(code, 2)

    def test_cli_json(self):
        self.mux("cli.mp4")
        r = subprocess.run([sys.executable, str(SCRIPT), "--root", str(self.root),
                            "--video", "cli.mp4", "--min-overlap-percent", "98",
                            "--max-start-delta-ms", "50", "--max-end-delta-ms", "50",
                            "--max-discontinuity-ms", "10"], stdout=subprocess.PIPE,
                           check=False, timeout=20)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("observed_interval_comparison", json.loads(r.stdout))


if __name__ == "__main__":
    unittest.main()
