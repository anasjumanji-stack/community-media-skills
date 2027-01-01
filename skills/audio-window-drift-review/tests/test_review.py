"""Neutral synthetic PCM fixtures with known timing; no recordings or music."""
import importlib.util
import json
import math
import os
from pathlib import Path
import random
import struct
import subprocess
import sys
import tempfile
import unittest
import wave
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "review.py"
spec = importlib.util.spec_from_file_location("drift_review", SCRIPT)
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)
RATE = 8000
TIMES = (.4, 1.2, 2.0)


def signal(seconds=3, seed=99):
    # Deterministic random piecewise-constant test signal, not a composition.
    rng = random.Random(seed)
    result = []
    for _ in range(int(RATE * seconds / 10)):
        result.extend([rng.randrange(-12000, 12001)] * 10)
    return result


@unittest.skipUnless(os.name == "posix", "safe POSIX descriptors required")
class LocalWaveTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def wav(self, name, samples, rate=RATE, width=2, channels=1):
        p = self.root / name
        if width == 1:
            raw = bytes(x + 128 for x in samples)
        else:
            raw = b"".join(int(x).to_bytes(width, "little", signed=True) for x in samples)
        with wave.open(str(p), "wb") as w:
            w.setnchannels(channels)
            w.setsampwidth(width)
            w.setframerate(rate)
            w.writeframes(raw)
        return p

    def run_review(self, ref="ref.wav", cand="cand.wav", times=TIMES,
                   window=250, lag=160, min_corr=.93, drift=8, delta=250):
        return review.review(self.root, ref, cand, times, window, lag, min_corr, drift, delta)

    def test_same_signal_no_offset_and_input_unchanged(self):
        x = signal()
        a = self.wav("ref.wav", x)
        b = self.wav("cand.wav", x)
        before = (a.read_bytes(), b.read_bytes())
        code, r = self.run_review()
        self.assertEqual(code, 0, r)
        self.assertEqual(r["median_reliable_lag_ms"], 0)
        self.assertEqual(r["reliable_lag_spread_ms"], 0)
        self.assertTrue(all(w["signed_correlation"] == 1 for w in r["windows"]))
        self.assertEqual((a.read_bytes(), b.read_bytes()), before)

    def test_known_leading_and_trailing_samples(self):
        x = signal()
        self.wav("ref.wav", x)
        self.wav("cand.wav", [0] * 800 + x + [0] * 400)
        code, r = self.run_review()
        self.assertEqual(code, 0, r)
        self.assertEqual(r["median_reliable_lag_ms"], 100.0)
        self.assertEqual(r["candidate_minus_reference_duration_ms"], 150.0)
        self.assertEqual(r["reliable_lag_spread_ms"], 0)

    def test_insertion_after_early_window_flags_lag_spread(self):
        x = signal()
        self.wav("ref.wav", x)
        split = RATE
        self.wav("cand.wav", x[:split] + [0] * 640 + x[split:])
        code, r = self.run_review()
        self.assertEqual(code, 1, r)
        self.assertIn("lag_spread_above_limit", r["flags"])
        self.assertAlmostEqual(r["windows"][0]["best_lag_ms"], 0)
        self.assertAlmostEqual(r["windows"][1]["best_lag_ms"], 80)
        self.assertAlmostEqual(r["windows"][2]["best_lag_ms"], 80)

    def test_candidate_earlier_than_reference(self):
        x = signal()
        self.wav("ref.wav", [0] * 600 + x)
        self.wav("cand.wav", x)
        code, r = self.run_review()
        self.assertEqual(code, 0, r)
        self.assertEqual(r["median_reliable_lag_ms"], -75.0)

    def test_duration_flag_separate_from_lag(self):
        x = signal()
        self.wav("ref.wav", x)
        self.wav("cand.wav", x + [0] * 800)
        code, r = self.run_review(delta=10)
        self.assertEqual(code, 1, r)
        self.assertIn("duration_difference_above_limit", r["flags"])
        self.assertEqual(r["median_reliable_lag_ms"], 0)

    def test_inverted_waveform_is_not_positive_match(self):
        x = signal()
        self.wav("ref.wav", x)
        self.wav("cand.wav", [-v for v in x])
        code, r = self.run_review(lag=0)
        self.assertEqual(code, 1, r)
        self.assertTrue(all("correlation_below_minimum" in w["flags"] for w in r["windows"]))
        self.assertTrue(all(w["signed_correlation"] == -1 for w in r["windows"]))

    def test_constant_window_not_a_match(self):
        self.wav("ref.wav", [0] * (RATE * 3))
        self.wav("cand.wav", [0] * (RATE * 3))
        code, r = self.run_review()
        self.assertEqual(code, 1, r)
        self.assertTrue(all("reference_uninformative" in w["flags"] for w in r["windows"]))
        self.assertIsNone(r["reliable_lag_spread_ms"])

    def test_periodic_signal_ambiguous(self):
        # One repeated 40-sample waveform, not a melody or composition.
        x = [v for _ in range(600) for v in ([1000] * 10 + [-1000] * 10 + [3000] * 10 + [-3000] * 10)]
        self.wav("ref.wav", x)
        self.wav("cand.wav", x)
        code, r = self.run_review()
        self.assertEqual(code, 1, r)
        self.assertTrue(all("ambiguous_separated_lag_peaks" in w["flags"] for w in r["windows"]))

    def test_search_edge_is_uncertain(self):
        x = signal()
        self.wav("ref.wav", x)
        self.wav("cand.wav", [0] * 800 + x)
        code, r = self.run_review(lag=100)
        self.assertEqual(code, 1, r)
        self.assertTrue(all("best_lag_at_search_edge" in w["flags"] for w in r["windows"]))

    def test_different_pcm_parameters_review(self):
        x = signal()
        self.wav("ref.wav", x)
        self.wav("cand.wav", x, rate=16000)
        code, r = self.run_review()
        self.assertEqual(code, 1)
        self.assertEqual(r["reason"], "pcm_parameters_differ")

    def test_stereo_opposing_channels_do_not_cancel(self):
        x = signal()
        stereo = [v for sample in x for v in (sample, -sample)]
        self.wav("ref.wav", stereo, channels=2)
        self.wav("cand.wav", [0] * 1600 + stereo, channels=2)
        code, r = self.run_review()
        self.assertEqual(code, 0, r)
        self.assertEqual(r["median_reliable_lag_ms"], 100)

    def test_pcm_widths(self):
        x = signal()
        for width in (1, 3, 4):
            with self.subTest(width=width):
                if width == 1:
                    vals = [v // 256 for v in x]
                else:
                    vals = x
                self.wav("ref.wav", vals, width=width)
                self.wav("cand.wav", vals, width=width)
                code, r = self.run_review()
                self.assertEqual(code, 0, r)

    def test_bad_missing_unsafe_same_file_and_truncated(self):
        p = self.wav("ref.wav", signal())
        code, r = self.run_review(cand="missing.wav")
        self.assertEqual(code, 2)
        (self.root / "link.wav").symlink_to(p)
        code, r = self.run_review(cand="link.wav")
        self.assertEqual(code, 2)
        code, r = self.run_review(cand="ref.wav")
        self.assertEqual(code, 2)
        self.assertEqual(r["reason"], "reference_and_candidate_same_file")
        self.wav("cand.wav", signal())
        q = self.root / "cand.wav"
        q.write_bytes(q.read_bytes()[:-4])
        code, r = self.run_review()
        self.assertEqual(code, 2)
        self.assertEqual(r["reason"], "truncated_pcm_data")
        q.write_bytes(b"invalid")
        code, r = self.run_review()
        self.assertEqual(code, 2)

    def test_reference_outside_media(self):
        self.wav("ref.wav", signal())
        self.wav("cand.wav", signal())
        code, r = self.run_review(times=(.4, 2.9))
        self.assertEqual(code, 2)
        self.assertEqual(r["reason"], "reference_window_outside_audio")

    def test_work_budget_rejects_before_correlation(self):
        x = signal()
        self.wav("ref.wav", x)
        self.wav("cand.wav", x)
        with mock.patch.object(review, "MAX_WORK", 1):
            code, r = self.run_review()
        self.assertEqual(code, 2)
        self.assertEqual(r["reason"], "correlation_work_budget_exceeded")

    def test_cli_json(self):
        x = signal()
        self.wav("ref.wav", x)
        self.wav("cand.wav", x)
        cmd = [sys.executable, str(SCRIPT), "--root", str(self.root),
               "--reference", "ref.wav", "--candidate", "cand.wav", "--times",
               ".4", "1.2", "--window-ms", "250", "--max-lag-ms", "160",
               "--min-correlation", ".93", "--max-drift-ms", "8", "--max-duration-delta-ms", "250"]
        p = subprocess.run(cmd, stdout=subprocess.PIPE, check=False, timeout=10)
        self.assertEqual(p.returncode, 0, p.stdout)
        self.assertEqual(json.loads(p.stdout)["reliable_windows"], 2)


class ParametersTests(unittest.TestCase):
    def test_invalid_parameters(self):
        for args in [((.1,), 250, 150, .9, 10, 100),
                     ((.1, .2), 250, 150, .9, 10, 100),
                     ((.1, 1), 250, 251, .9, 10, 100),
                     ((.1, 1), 250, 100, float("nan"), 10, 100),
                     ((.1, 1), 250, 100, .9, -1, 100)]:
            with self.subTest(args=args), self.assertRaises(review.ReviewError):
                review.validate_parameters(*args)


if __name__ == "__main__":
    unittest.main()
