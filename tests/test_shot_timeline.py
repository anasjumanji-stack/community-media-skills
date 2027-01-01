"""Synthetic timeline tests; no media, external services or private data."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "skills/shot-timeline-continuity-review/scripts/review.py"
spec = importlib.util.spec_from_file_location("timeline_review", SCRIPT)
timeline = importlib.util.module_from_spec(spec)
spec.loader.exec_module(timeline)


class TimelineTests(unittest.TestCase):
    def setUp(self):
        self.doc = {"version": 1, "duration_ms": 12000, "require_two_hints": True,
                    "cta": {"policy": "hold", "min_hold_ms": 3000},
                    "shots": [
                        {"shot_id": f"shot-{i}", "event_id": f"event-{i}", "kind": kind,
                         "start_ms": i*3000, "end_ms": (i+1)*3000}
                        for i, kind in enumerate(("opening", "hint", "hint", "cta"))]}

    def codes(self):
        return [x["code"] for x in timeline.review(self.doc)["issues"]]

    def test_valid(self):
        result = timeline.review(self.doc)
        self.assertTrue(result["plan_consistent"])
        self.assertEqual(result["guidance_warnings"], [])
        self.assertFalse(result["rendered_action_verified"])

    def test_gap(self):
        self.doc["shots"][1]["start_ms"] = 3100
        self.assertIn("gap", self.codes())

    def test_overlap(self):
        self.doc["shots"][1]["start_ms"] = 2900
        self.assertIn("overlap", self.codes())

    def test_initial_gap(self):
        self.doc["shots"][0]["start_ms"] = 10
        self.assertIn("gap", self.codes())

    def test_nonmonotonic(self):
        self.doc["shots"][2]["start_ms"] = 100
        self.assertIn("nonmonotonic_start", self.codes())

    def test_final_end(self):
        self.doc["duration_ms"] = 12001
        self.assertIn("final_end_mismatch", self.codes())

    def test_invalid_interval(self):
        self.doc["shots"][0]["end_ms"] = True
        self.assertIn("invalid_interval", self.codes())

    def test_dup_event(self):
        self.doc["shots"][2]["event_id"] = self.doc["shots"][1]["event_id"]
        self.assertIn("duplicate_event_id", self.codes())
        self.assertIn("insufficient_distinct_hint_events", self.codes())

    def test_dup_shot(self):
        self.doc["shots"][2]["shot_id"] = self.doc["shots"][1]["shot_id"]
        self.assertIn("duplicate_shot_id", self.codes())

    def test_hint_optional(self):
        self.doc["require_two_hints"] = False
        self.doc["shots"][2]["kind"] = "action"
        self.assertTrue(timeline.review(self.doc)["plan_consistent"])

    def test_cta_skip(self):
        self.doc["cta"] = {"policy": "skip"}
        self.assertIn("unexpected_cta", self.codes())
        self.doc["shots"][3]["kind"] = "reveal"
        self.assertTrue(timeline.review(self.doc)["plan_consistent"])

    def test_cta_not_last(self):
        self.doc["shots"][2]["kind"] = "cta"
        self.doc["shots"][3]["kind"] = "reveal"
        self.assertIn("cta_not_last", self.codes())

    def test_cta_too_short(self):
        self.doc["cta"]["min_hold_ms"] = 3500
        self.assertIn("cta_hold_too_short", self.codes())

    def test_multiple_cta(self):
        self.doc["shots"][1]["kind"] = "cta"
        self.assertIn("cta_count_mismatch", self.codes())

    def test_length_guidance_warning_not_failure(self):
        self.doc["guidance"] = {"min_ms": 4000, "max_ms": 5000}
        result = timeline.review(self.doc)
        self.assertTrue(result["plan_consistent"])
        self.assertEqual(len(result["guidance_warnings"]), 3)

    def test_privacy(self):
        result = json.dumps(timeline.review(self.doc))
        self.assertNotIn("event-0", result)
        self.assertNotIn("shot-0", result)

    def test_size_and_symlink(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td).resolve() / "timeline.json"
            path.write_text(json.dumps(self.doc))
            self.assertTrue(timeline.review(timeline.read_local(path))["plan_consistent"])
            alias = path.parent / "alias.json"
            alias.symlink_to(path)
            with self.assertRaises(OSError):
                timeline.read_local(alias)
            path.write_bytes(b"x" * (timeline.MAX_BYTES + 1))
            with self.assertRaises(timeline.InputError):
                timeline.read_local(path)

    def test_duplicate_key(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td).resolve() / "timeline.json"
            path.write_text('{"version":1,"version":1}')
            with self.assertRaises(timeline.InputError):
                timeline.read_local(path)

if __name__ == "__main__":
    unittest.main()
