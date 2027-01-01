"""Synthetic constant-level PCM and simple quiet tone fixtures, not music."""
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
spec = importlib.util.spec_from_file_location("silence_review", SCRIPT)
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)
RATE = 8000


def pcm_sample(value, width):
    if width == 1:
        return bytes([int(value) + 128])
    return int(value).to_bytes(width, "little", signed=True)


def fixture_bytes(segments, width=2, channels=1):
    """segments: pairs (milliseconds, per-channel normalized constant levels)."""
    scale = 1 << (width * 8 - 1)
    chunks = []
    for ms, levels in segments:
        assert len(levels) == channels
        values = [round(x * scale) for x in levels]
        one = b"".join(pcm_sample(x, width) for x in values)
        chunks.append(one * (RATE * ms // 1000))
    return b"".join(chunks)


@unittest.skipUnless(os.name == "posix", "safe local descriptors require POSIX")
class LocalWaveTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def wav(self, name, segments, width=2, channels=1, rate=RATE):
        path = self.root / name
        with wave.open(str(path), "wb") as out:
            out.setnchannels(channels)
            out.setsampwidth(width)
            out.setframerate(rate)
            out.writeframes(fixture_bytes(segments, width, channels))
        return path

    def run_review(self, name, threshold=-40, window=50, minimum=200):
        return review.review(self.root, name, threshold, window, minimum)

    def test_known_leading_internal_and_tail(self):
        path = self.wav("known.wav", [(200, [0]), (300, [.25]), (200, [0]),
                                      (300, [-.25]), (100, [0])])
        old = path.read_bytes()
        code, r = self.run_review("known.wav")
        self.assertEqual(code, 1, r)
        self.assertEqual(r["estimated_onset_seconds"], .2)
        self.assertEqual(r["leading_quiet"]["duration_ms"], 200)
        self.assertEqual(r["trailing_quiet"]["duration_ms"], 100)
        self.assertEqual(r["internal_gap_count"], 1)
        self.assertEqual(r["flagged_internal_gap_count"], 1)
        self.assertEqual(r["internal_gaps"][0]["start_frame"], 4000)
        self.assertEqual(r["internal_gaps"][0]["end_frame_exclusive"], 5600)
        self.assertEqual(r["internal_gaps"][0]["duration_ms"], 200)
        self.assertEqual(path.read_bytes(), old)

    def test_short_internal_gap_reported_not_flagged(self):
        self.wav("short.wav", [(200, [.25]), (50, [0]), (200, [.25])])
        code, r = self.run_review("short.wav", minimum=100)
        self.assertEqual(code, 0, r)
        self.assertEqual(r["internal_gap_count"], 1)
        self.assertFalse(r["internal_gaps"][0]["flagged"])
        self.assertEqual(r["leading_quiet"]["duration_ms"], 0)
        self.assertEqual(r["trailing_quiet"]["duration_ms"], 0)

    def test_all_quiet_has_no_invented_onset(self):
        self.wav("quiet.wav", [(250, [0])])
        code, r = self.run_review("quiet.wav")
        self.assertEqual(code, 1, r)
        self.assertEqual(r["reason"], "all_windows_quiet")
        self.assertIsNone(r["estimated_onset_seconds"])
        self.assertIsNone(r["leading_quiet"])
        self.assertIsNone(r["trailing_quiet"])
        self.assertEqual(r["all_quiet"]["duration_ms"], 250)
        self.assertEqual(r["internal_gaps"], [])

    def test_stereo_any_active_channel(self):
        self.wav("stereo.wav", [(100, [0, 0]), (100, [0, .2]),
                                (100, [.2, 0]), (100, [0, 0])], channels=2)
        code, r = self.run_review("stereo.wav")
        self.assertEqual(code, 0, r)
        self.assertEqual(r["leading_quiet"]["duration_ms"], 100)
        self.assertEqual(r["trailing_quiet"]["duration_ms"], 100)
        self.assertEqual(r["internal_gap_count"], 0)

    def test_unsigned_8bit_and_signed_24_32bit(self):
        for width in (1, 3, 4):
            with self.subTest(width=width):
                self.wav("width.wav", [(100, [0]), (100, [-.25]), (100, [0])], width=width)
                code, r = self.run_review("width.wav")
                self.assertEqual(code, 0, r)
                self.assertEqual(r["analysis"]["bits_per_sample"], width * 8)
                self.assertEqual(r["estimated_onset_seconds"], .1)
                self.assertEqual(r["trailing_quiet"]["duration_ms"], 100)

    def test_partial_last_window_retained(self):
        self.wav("partial.wav", [(100, [.25]), (25, [0])])
        code, r = self.run_review("partial.wav", window=50)
        self.assertEqual(code, 0, r)
        self.assertEqual(r["trailing_quiet"]["duration_ms"], 25)
        self.assertEqual(r["analysis"]["quiet_windows"], 1)

    def test_low_level_tone_threshold_not_music(self):
        p = self.root / "quiet-tone.wav"
        # A single 200 Hz laboratory sine tone well below -40 dBFS.
        raw = b"".join(struct.pack("<h", round(32 * math.sin(2 * math.pi * 200 * i / RATE)))
                       for i in range(RATE // 4))
        with wave.open(str(p), "wb") as out:
            out.setnchannels(1)
            out.setsampwidth(2)
            out.setframerate(RATE)
            out.writeframes(raw)
        code, r = self.run_review("quiet-tone.wav", threshold=-40)
        self.assertEqual(code, 1, r)
        self.assertEqual(r["reason"], "all_windows_quiet")
        code, r = self.run_review("quiet-tone.wav", threshold=-80)
        self.assertEqual(code, 0, r)
        self.assertEqual(r["estimated_onset_seconds"], 0)

    def test_truncated_and_invalid_wav(self):
        p = self.wav("truncated.wav", [(250, [.25])])
        p.write_bytes(p.read_bytes()[:-20])
        code, r = self.run_review("truncated.wav")
        self.assertEqual(code, 2)
        self.assertEqual(r["reason"], "truncated_pcm_data")
        (self.root / "bad.wav").write_bytes(b"not a wav")
        code, r = self.run_review("bad.wav")
        self.assertEqual(code, 2)
        self.assertEqual(r["reason"], "invalid_or_unsupported_wave")

    def test_zero_frames_and_bad_rate(self):
        self.wav("empty.wav", [])
        code, r = self.run_review("empty.wav")
        self.assertEqual(code, 2)
        self.assertEqual(r["reason"], "audio_duration_or_sample_bounds_exceeded")
        self.wav("rate.wav", [(100, [.2])], rate=4000)
        code, r = self.run_review("rate.wav")
        self.assertEqual(code, 2)
        self.assertEqual(r["reason"], "unsupported_pcm_format")

    def test_declared_duration_and_window_bounds_before_decode(self):
        def declared(name, frames):
            # A tiny synthetic malformed header declaring many missing samples;
            # this must be rejected before any attempt to process those samples.
            size = frames * 2
            header = struct.pack("<4sI4s4sIHHIIHH4sI", b"RIFF", 36 + size, b"WAVE", b"fmt ",
                                 16, 1, 1, RATE, RATE * 2, 2, 16, b"data", size)
            (self.root / name).write_bytes(header)
        declared("too-long.wav", RATE * 601)
        code, r = self.run_review("too-long.wav")
        self.assertEqual(code, 2)
        self.assertEqual(r["reason"], "audio_duration_or_sample_bounds_exceeded")
        declared("too-many-windows.wav", RATE * 201)
        code, r = self.run_review("too-many-windows.wav", window=10)
        self.assertEqual(code, 2)
        self.assertEqual(r["reason"], "window_count_bounds_exceeded")

    def test_oversized_regular_file_rejected_before_decode(self):
        path = self.root / "oversized.wav"
        with path.open("wb") as out:
            out.truncate(review.MAX_FILE + 1)
        code, r = self.run_review("oversized.wav")
        self.assertEqual(code, 2)
        self.assertEqual(r["reason"], "not_regular_or_size_out_of_bounds")

    def test_symlink_fifo_path_traversal(self):
        p = self.wav("normal.wav", [(100, [.2])])
        (self.root / "link.wav").symlink_to(p)
        os.mkfifo(self.root / "pipe.wav")
        for name in ("link.wav", "pipe.wav", "../normal.wav", str(p), ".hidden.wav"):
            with self.subTest(name=name):
                code, r = self.run_review(name)
                self.assertEqual(code, 2, r)

    def test_cli_json_and_exit_code(self):
        self.wav("cli.wav", [(100, [.2]), (100, [0]), (100, [.2])])
        r = subprocess.run([sys.executable, str(SCRIPT), "--root", str(self.root),
                            "--wave", "cli.wav", "--threshold-dbfs", "-40",
                            "--window-ms", "50", "--min-gap-ms", "100"],
                           stdout=subprocess.PIPE, check=False, timeout=5)
        self.assertEqual(r.returncode, 1)
        self.assertEqual(json.loads(r.stdout)["flagged_internal_gap_count"], 1)


class ParameterTests(unittest.TestCase):
    def test_invalid_parameters(self):
        for threshold, window, minimum in [(float("nan"), 20, 100), (-101, 20, 100),
                                           (0, 20, 100), (-40, 9, 100),
                                           (-40, 1001, 100), (-40, 20, -1)]:
            with self.subTest(threshold=threshold, window=window, minimum=minimum):
                with self.assertRaises(review.ReviewError):
                    review.parameters(threshold, window, minimum)

    def test_rms_normalization_8bit_zero(self):
        self.assertEqual(review.max_channel_mean_square(bytes([128] * 8), 1, 1, 8), 0)

    def test_full_scale_signed_pcm(self):
        self.assertEqual(review.max_channel_mean_square(struct.pack("<h", -32768), 2, 1, 1), 1)


if __name__ == "__main__":
    unittest.main()
