"""Synthetic geometry tests; no actual user media, platform profiles or accounts."""
import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "review.py"
spec = importlib.util.spec_from_file_location("safe_review", SCRIPT)
review = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = review
spec.loader.exec_module(review)


def box(x, y, w, h):
    return {"x": x, "y": y, "width": w, "height": h}


def overlay(name, x, y, w, h):
    return {"id": name, "box": box(x, y, w, h)}


def fixture():
    return {"schema_version": 1, "canvas": {"width_px": 100, "height_px": 200},
            "units": "px", "safe_regions": {"custom": box(10, 20, 80, 160),
                                           "other": box(20, 30, 60, 140)},
            "shots": [{"id": "one", "safe_region_id": "custom",
                       "overlays": [overlay("title", 10, 20, 80, 20),
                                    overlay("caption", 10, 160, 80, 20)]}]}


def run(obj):
    return review.parse_and_review(json.dumps(obj).encode("utf-8"))


class GeometryTests(unittest.TestCase):
    def test_exact_boundary_pass(self):
        code, report = run(fixture())
        self.assertEqual(code, 0, report)
        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["summary"]["canvas_crop"], 0)
        self.assertEqual(report["summary"]["safe_region_breach"], 0)

    def test_safe_breach_without_canvas_crop(self):
        d = fixture()
        d["shots"][0]["overlays"] = [overlay("title", 5, 20, 80, 20)]
        code, report = run(d)
        self.assertEqual(code, 1)
        o = report["shots"][0]["overlays"][0]
        self.assertEqual(o["canvas_crop"], {})
        self.assertEqual(o["safe_region_breach"], {"left": 5})

    def test_crop_and_visible_box(self):
        d = fixture()
        d["shots"][0]["overlays"] = [overlay("title", -5, 170, 45, 40)]
        code, report = run(d)
        self.assertEqual(code, 1)
        o = report["shots"][0]["overlays"][0]
        self.assertEqual(o["canvas_crop"], {"left": 5, "bottom": 10})
        self.assertEqual(o["safe_region_breach"], {"left": 15, "bottom": 30})
        self.assertEqual(o["visible_box"], box(0, 170, 40, 30))

    def test_wholly_cropped_and_outside_overlap(self):
        d = fixture()
        d["shots"][0]["overlays"] = [overlay("one", -20, 30, 10, 20),
                                    overlay("two", -19, 35, 9, 15)]
        code, report = run(d)
        self.assertEqual(code, 1)
        self.assertIsNone(report["shots"][0]["overlays"][0]["visible_box"])
        self.assertEqual(report["summary"]["overlap_pairs"], 1)
        self.assertEqual(report["summary"]["visible_overlap_pairs"], 0)
        self.assertEqual(report["shots"][0]["overlaps"][0]["visible_area"], 0)

    def test_positive_intersection(self):
        d = fixture()
        d["shots"][0]["overlays"] = [overlay("one", 20, 30, 35, 40),
                                    overlay("two", 40, 50, 30, 30)]
        code, report = run(d)
        self.assertEqual(code, 1)
        cross = report["shots"][0]["overlaps"][0]
        self.assertEqual(cross["intersection"], box(40, 50, 15, 20))
        self.assertEqual(cross["area"], 300)
        self.assertEqual(cross["visible_area"], 300)
        self.assertEqual(report["area_units"], "px^2")

    def test_touching_edge_is_not_overlap(self):
        d = fixture()
        d["shots"][0]["overlays"] = [overlay("one", 10, 20, 40, 30),
                                    overlay("two", 50, 20, 40, 30)]
        code, report = run(d)
        self.assertEqual(code, 0, report)
        self.assertEqual(report["summary"]["overlap_pairs"], 0)

    def test_separate_shots_do_not_overlap(self):
        d = fixture()
        d["shots"][0]["overlays"] = [overlay("title", 20, 30, 60, 40)]
        d["shots"].append({"id": "two", "safe_region_id": "other",
                           "overlays": [overlay("title", 20, 30, 60, 40)]})
        code, report = run(d)
        self.assertEqual(code, 0, report)
        self.assertEqual(report["summary"]["overlap_pairs"], 0)
        self.assertEqual(report["summary"]["shots"], 2)

    def test_normalized_exact_boundary_and_area(self):
        d = fixture()
        d["units"] = "normalized"
        d["safe_regions"] = {"custom": box(.1, .1, .8, .8)}
        d["shots"][0]["overlays"] = [overlay("one", .1, .2, .3, .3),
                                    overlay("two", .3, .4, .3, .3),
                                    overlay("last", .8, .8, .1, .1)]
        code, report = run(d)
        self.assertEqual(code, 1)
        self.assertEqual(report["summary"]["safe_region_breach"], 0)
        self.assertEqual(report["area_units"], "fraction_of_canvas_area")
        self.assertEqual(report["shots"][0]["overlaps"][0]["area"], .01)

    def test_empty_overlay_shot_is_valid(self):
        d = fixture()
        d["shots"][0]["overlays"] = []
        code, r = run(d)
        self.assertEqual(code, 0)
        self.assertEqual(r["summary"]["overlays"], 0)


class InvalidTests(unittest.TestCase):
    def assert_invalid(self, d, reason):
        code, r = run(d)
        self.assertEqual(code, 2, r)
        self.assertEqual(r["reason"], reason)

    def test_units_and_schema_reject(self):
        d = fixture()
        d["units"] = "percent"
        self.assert_invalid(d, "unsupported_units")
        d = fixture()
        d["schema_version"] = 2
        self.assert_invalid(d, "unsupported_schema_version")

    def test_unknown_or_outside_safe_region(self):
        d = fixture()
        d["shots"][0]["safe_region_id"] = "unknown"
        self.assert_invalid(d, "unknown_safe_region")
        d = fixture()
        d["safe_regions"]["custom"] = box(10, 20, 95, 160)
        self.assert_invalid(d, "safe_region_outside_canvas")

    def test_duplicate_ids(self):
        d = fixture()
        d["shots"].append(copy.deepcopy(d["shots"][0]))
        self.assert_invalid(d, "duplicate_shot_id")
        d = fixture()
        d["shots"][0]["overlays"].append(overlay("title", 20, 30, 10, 10))
        self.assert_invalid(d, "duplicate_overlay_id_in_shot")

    def test_bad_rectangles(self):
        for val, reason in [(-1, "nonpositive_dimension"), (0, "nonpositive_dimension"),
                            (True, "coordinate_not_a_number"), ("12", "coordinate_not_a_number"),
                            (9999, "coordinate_out_of_bounds"), (.123456789, "coordinate_precision_exceeded")]:
            with self.subTest(val=val):
                d = fixture()
                d["shots"][0]["overlays"][0]["box"]["width"] = val
                self.assert_invalid(d, reason)

    def test_bounds(self):
        d = fixture()
        d["canvas"]["width_px"] = 16_385
        self.assert_invalid(d, "invalid_canvas_dimension")
        d = fixture()
        d["shots"][0]["overlays"] = [overlay(f"o{i}", 10, 20, 1, 1) for i in range(25)]
        self.assert_invalid(d, "invalid_array_length")
        code, report = review.parse_and_review(b" " * (review.MAX_BYTES + 1))
        self.assertEqual(code, 2)
        self.assertEqual(report["reason"], "input_size_out_of_bounds")

    def test_total_bound(self):
        d = fixture()
        d["shots"] = [{"id": f"s{i}", "safe_region_id": "custom",
                       "overlays": [overlay(f"o{j}", 10, 20, 1, 1) for j in range(24)]}
                      for i in range(26)]
        self.assert_invalid(d, "too_many_total_overlays")

    def test_nonfinite_duplicate_unknown_or_broken_json(self):
        for payload, reason in [(b'{"x":NaN}', "nonfinite_json_number"),
                                (b'{"x":1,"x":2}', "duplicate_json_key"),
                                (b'{', "invalid_json_or_numeric_input"),
                                (b'\xff', "invalid_json_or_numeric_input")]:
            with self.subTest(payload=payload):
                code, report = review.parse_and_review(payload)
                self.assertEqual(code, 2)
                self.assertEqual(report["reason"], reason)
        d = fixture()
        d["shots"][0]["text"] = "unexpected field"
        self.assert_invalid(d, "unexpected_or_missing_fields")

    def test_cli_exit_codes(self):
        good = subprocess.run([sys.executable, str(SCRIPT)], input=json.dumps(fixture()).encode(),
                              stdout=subprocess.PIPE, check=False, timeout=5)
        self.assertEqual(good.returncode, 0)
        self.assertEqual(json.loads(good.stdout)["status"], "pass")
        bad = subprocess.run([sys.executable, str(SCRIPT)], input=b"{",
                             stdout=subprocess.PIPE, check=False, timeout=5)
        self.assertEqual(bad.returncode, 2)
        self.assertEqual(json.loads(bad.stdout)["status"], "invalid")


if __name__ == "__main__":
    unittest.main()
