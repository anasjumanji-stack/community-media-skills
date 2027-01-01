"""Synthetic constant/pulse PCM fixtures, not music or user recordings."""
import importlib.util
import json
import math
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import wave

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "review.py"
spec = importlib.util.spec_from_file_location("level_review", SCRIPT)
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)
RATE = 8000


def pack(value, width):
    if width == 1:
        return bytes([int(value) + 128])
    return int(value).to_bytes(width, "little", signed=True)


@unittest.skipUnless(os.name == "posix", "safe POSIX descriptors required")
class LocalWaveTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def wav(self, name, frames, width=2, channels=1, rate=RATE, repeat=1):
        p = self.root / name
        raw = b"".join(pack(sample, width) for frame in frames for sample in frame) * repeat
        with wave.open(str(p), "wb") as w:
            w.setnchannels(channels)
            w.setsampwidth(width)
            w.setframerate(rate)
            w.writeframes(raw)
        return p

    def run_review(self, name, peak=-1, low=-80, high=0, clipped=0, dc=.02):
        return review.review(self.root, name, peak, low, high, clipped, dc)

    def test_known_balanced_constant_samples_and_input_unchanged(self):
        p = self.wav("balanced.wav", [(8192,), (-8192,)], repeat=8000)
        old = p.read_bytes()
        code, r = self.run_review("balanced.wav")
        self.assertEqual(code, 0, r)
        c = r["channels"][0]
        self.assertAlmostEqual(c["sample_peak_linear"], .25)
        self.assertAlmostEqual(c["rms_linear"], .25)
        self.assertAlmostEqual(c["sample_peak_dbfs"], 20 * math.log10(.25), places=7)
        self.assertEqual(c["rms_dbfs"], c["sample_peak_dbfs"])
        self.assertEqual(c["dc_offset_normalized"], 0)
        self.assertEqual(c["clipped_sample_count"], 0)
        self.assertEqual(p.read_bytes(), old)

    def test_exact_asymmetric_rails_and_dc(self):
        self.wav("rails.wav", [(-32768,), (32767,), (32767,), (0,)])
        code, r = self.run_review("rails.wav", peak=-1, dc=.01)
        self.assertEqual(code, 1, r)
        c = r["channels"][0]
        self.assertEqual(c["sample_peak_dbfs"], 0)
        self.assertEqual(c["negative_rail_sample_count"], 1)
        self.assertEqual(c["positive_rail_sample_count"], 2)
        self.assertEqual(c["clipped_sample_count"], 3)
        self.assertAlmostEqual(c["dc_offset_normalized"], 32766 / (4 * 32768), places=8)
        self.assertIn("sample_peak_above_limit", c["flags"])
        self.assertIn("digital_rail_hits_above_limit", c["flags"])
        self.assertIn("absolute_dc_above_limit", c["flags"])

    def test_one_silent_stereo_channel_not_hidden(self):
        self.wav("stereo.wav", [(0, 4096), (0, -4096)], channels=2, repeat=600)
        code, r = self.run_review("stereo.wav")
        self.assertEqual(code, 1, r)
        left, right = r["channels"]
        self.assertEqual(left["sample_peak_linear"], 0)
        self.assertIsNone(left["rms_dbfs"])
        self.assertEqual(left["flags"], ["rms_below_minimum"])
        self.assertAlmostEqual(right["rms_linear"], .125)
        self.assertEqual(right["flags"], [])
        self.assertEqual(r["summary"]["flagged_channels"], 1)

    def test_rms_includes_quiet_and_flags_independently(self):
        self.wav("pulse.wav", [(16384,), (0,), (0,), (0,)])
        code, r = self.run_review("pulse.wav", high=-13, dc=.2)
        self.assertEqual(code, 1, r)
        c = r["channels"][0]
        self.assertEqual(c["sample_peak_linear"], .5)
        self.assertEqual(c["rms_linear"], .25)
        self.assertEqual(c["flags"], ["rms_above_maximum"])

    def test_clip_rail_count_per_channel_and_threshold_equality(self):
        self.wav("rails2.wav", [(-32768, 0), (32767, 32767)], channels=2)
        code, r = self.run_review("rails2.wav", peak=0, clipped=2, dc=1)
        self.assertEqual(code, 0, r)
        self.assertEqual([c["clipped_sample_count"] for c in r["channels"]], [2, 1])
        self.assertEqual(r["summary"]["total_digital_rail_hits"], 3)

    def test_pcm_widths_and_signed_mean(self):
        for width in (1, 3, 4):
            with self.subTest(width=width):
                scale = 1 << (width * 8 - 1)
                self.wav("width.wav", [(-scale // 4,), (scale // 4,)], width=width)
                code, r = self.run_review("width.wav")
                self.assertEqual(code, 0, r)
                self.assertEqual(r["media"]["bits_per_sample"], width * 8)
                self.assertEqual(r["channels"][0]["rms_linear"], .25)
                self.assertEqual(r["channels"][0]["dc_offset_normalized"], 0)
                self.assertEqual(r["channels"][0]["clipped_sample_count"], 0)

    def test_quiet_file_null_dbfs(self):
        self.wav("quiet.wav", [(0,)] * 20, width=1)
        code, r = self.run_review("quiet.wav")
        self.assertEqual(code, 1, r)
        c = r["channels"][0]
        self.assertEqual(c["rms_linear"], 0)
        self.assertIsNone(c["rms_dbfs"])
        self.assertIsNone(c["sample_peak_dbfs"])
        self.assertEqual(c["clipped_sample_count"], 0)

    def test_truncation_and_malformed(self):
        p = self.wav("trunc.wav", [(0,)] * 100)
        p.write_bytes(p.read_bytes()[:-4])
        code, r = self.run_review("trunc.wav")
        self.assertEqual(code, 2)
        self.assertEqual(r["reason"], "truncated_pcm_data")
        (self.root / "bad.wav").write_bytes(b"not RIFF")
        code, r = self.run_review("bad.wav")
        self.assertEqual(code, 2)
        self.assertEqual(r["reason"], "invalid_or_unsupported_wave")

    def test_zero_frames_and_unsupported_rate(self):
        self.wav("empty.wav", [])
        code, r = self.run_review("empty.wav")
        self.assertEqual(code, 2)
        self.assertEqual(r["reason"], "audio_duration_or_sample_bounds_exceeded")
        self.wav("rate.wav", [(1,)] * 20, rate=4000)
        code, r = self.run_review("rate.wav")
        self.assertEqual(code, 2)
        self.assertEqual(r["reason"], "unsupported_pcm_format")

    def test_declared_duration_bounds_before_decode(self):
        size = RATE * 601 * 2
        header = struct.pack("<4sI4s4sIHHIIHH4sI", b"RIFF", 36 + size, b"WAVE", b"fmt ",
                             16, 1, 1, RATE, RATE * 2, 2, 16, b"data", size)
        (self.root / "long.wav").write_bytes(header)
        code, r = self.run_review("long.wav")
        self.assertEqual(code, 2)
        self.assertEqual(r["reason"], "audio_duration_or_sample_bounds_exceeded")

    def test_oversize_and_unsafe_paths(self):
        with (self.root / "large.wav").open("wb") as out:
            out.truncate(review.MAX_FILE + 1)
        code, r = self.run_review("large.wav")
        self.assertEqual(code, 2)
        self.assertEqual(r["reason"], "not_regular_or_size_out_of_bounds")
        p = self.wav("normal.wav", [(300,), (-300,)])
        (self.root / "link.wav").symlink_to(p)
        os.mkfifo(self.root / "pipe.wav")
        for name in ("link.wav", "pipe.wav", "../normal.wav", str(p), ".hidden.wav"):
            with self.subTest(name=name):
                code, r = self.run_review(name)
                self.assertEqual(code, 2, r)

    def test_cli_structured_review(self):
        self.wav("cli.wav", [(-32768,), (32767,)])
        r = subprocess.run([sys.executable, str(SCRIPT), "--root", str(self.root),
                            "--wave", "cli.wav", "--max-peak-dbfs", "-1",
                            "--min-rms-dbfs", "-40", "--max-rms-dbfs", "0",
                            "--max-clipped-samples", "0", "--max-abs-dc", ".02"],
                           stdout=subprocess.PIPE, check=False, timeout=5)
        self.assertEqual(r.returncode, 1)
        self.assertEqual(json.loads(r.stdout)["summary"]["total_digital_rail_hits"], 2)


class ThresholdTests(unittest.TestCase):
    def test_invalid_thresholds(self):
        for args in [(float("nan"), -80, -10, 0, .02),
                     (1, -80, -10, 0, .02),
                     (-1, -10, -20, 0, .02),
                     (-1, -80, -10, -1, .02),
                     (-1, -80, -10, 0, 1.1)]:
            with self.subTest(args=args), self.assertRaises(review.ReviewError):
                review.validate_thresholds(*args)

    def test_zero_dbfs_null(self):
        self.assertIsNone(review.dbfs(0))
        self.assertEqual(review.dbfs(1), 0)


if __name__ == "__main__":
    unittest.main()
