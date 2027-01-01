import copy
import json
import math
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import review


def opaque(*rgb):
    return {"state": "opaque", "rgb": list(rgb)}


def overlay(aid="title-a", fg=None, bg=None, minimum=4.5):
    return {"id": aid,
            "foreground": fg if fg is not None else opaque(255, 255, 255),
            "background": bg if bg is not None else opaque(0, 0, 0),
            "minimum_ratio": minimum}


def manifest(*items):
    return {"version": 1, "overlays": list(items)}


class ContrastTests(unittest.TestCase):
    def test_black_white_maximum_both_orders(self):
        self.assertAlmostEqual(review.contrast([0]*3, [255]*3), 21.0)
        self.assertAlmostEqual(review.contrast([255]*3, [0]*3), 21.0)
        r = review.review(manifest(overlay(minimum=21)))
        self.assertEqual(r["results"][0]["status"], "meets_threshold")

    def test_identical_colors_minimum(self):
        self.assertEqual(review.contrast([3, 116, 197], [3, 116, 197]), 1.0)
        r = review.review(manifest(overlay(fg=opaque(9, 9, 9), bg=opaque(9, 9, 9),
                                          minimum=1)))
        self.assertEqual(r["results"][0]["status"], "meets_threshold")

    def test_threshold_edge_uses_unrounded_ratio(self):
        r = review.review(manifest(overlay(fg=opaque(119, 119, 119),
                                          bg=opaque(255, 255, 255), minimum=4.5)))
        actual = r["results"][0]["ratio"]
        self.assertAlmostEqual(actual, 4.478089453577214)
        self.assertEqual(r["results"][0]["status"], "below_threshold")
        r = review.review(manifest(overlay(fg=opaque(119, 119, 119),
                                          bg=opaque(255, 255, 255), minimum=actual)))
        self.assertEqual(r["results"][0]["status"], "meets_threshold")
        r = review.review(manifest(overlay(fg=opaque(119, 119, 119),
                                          bg=opaque(255, 255, 255),
                                          minimum=math.nextafter(actual, math.inf))))
        self.assertEqual(r["results"][0]["status"], "below_threshold")

    def test_linearization_breakpoint_and_primary_weights(self):
        self.assertAlmostEqual(review.linear_channel(10), 10/255/12.92)
        self.assertAlmostEqual(review.linear_channel(11), ((11/255+0.055)/1.055)**2.4)
        self.assertAlmostEqual(review.luminance([255, 0, 0]), .2126)
        self.assertAlmostEqual(review.luminance([0, 255, 0]), .7152)
        self.assertAlmostEqual(review.luminance([0, 0, 255]), .0722)

    def test_opaque_contrast_symmetry_and_range(self):
        samples = ([1, 19, 254], [100, 129, 180], [220, 1, 18], [0, 0, 0])
        for a in samples:
            for b in samples:
                q = review.contrast(a, b)
                self.assertEqual(q, review.contrast(b, a))
                self.assertTrue(1 <= q <= 21)

    def test_transparent_foreground_held(self):
        row = review.review(manifest(overlay(fg={"state": "transparent"})))["results"][0]
        self.assertEqual(row["status"], "held")
        self.assertIsNone(row["ratio"])
        self.assertEqual(row["reasons"], ["foreground_transparent"])

    def test_both_colors_held(self):
        row = review.review(manifest(overlay(fg={"state": "unknown"},
                                             bg={"state": "transparent"})))["results"][0]
        self.assertEqual(row["status"], "held")
        self.assertIsNone(row["ratio"])
        self.assertEqual(row["reasons"], ["foreground_unknown", "background_transparent"])

    def test_mixed_summary(self):
        r = review.review(manifest(overlay("pass"), overlay("hold", bg={"state":"unknown"}),
                           overlay("fail", fg=opaque(0, 0, 0), bg=opaque(0, 0, 0))))
        self.assertEqual(r["status"], "review_needed")
        self.assertEqual(r["counts"], {"meets_threshold": 1, "below_threshold": 1, "held": 1})

    def test_malformed_rgb_types(self):
        for rgb in ([True, 2, 3], [1.0, 2, 3], [1, 2], [256, 1, 2], [-1, 2, 3], "fff"):
            with self.subTest(rgb=rgb), self.assertRaises(review.Invalid):
                review.review(manifest(overlay(fg={"state": "opaque", "rgb": rgb})))

    def test_invalid_color_states_and_estimates(self):
        for color in ({"state":"unknown", "rgb":[0]*3}, {"state":"transparent","rgb":[0]*3},
                      {"state":"other"}, {"state":[]}, {"state":"opaque"}, []):
            with self.subTest(color=color), self.assertRaises(review.Invalid):
                review.review(manifest(overlay(bg=color)))

    def test_missing_and_invalid_threshold(self):
        for t in (True, None, "4.5", .5, 21.001, float("nan"), float("inf"), 10**500):
            with self.subTest(t=t), self.assertRaises(review.Invalid):
                review.review(manifest(overlay(minimum=t)))
        a = overlay()
        del a["minimum_ratio"]
        with self.assertRaises(review.Invalid):
            review.review(manifest(a))

    def test_duplicate_id_version_and_bounds(self):
        for form in (manifest(overlay(), overlay()), {"version":True,"overlays":[overlay()]},
                     {"version":1,"overlays":[]}, manifest(overlay("not/opaque"))):
            with self.subTest(form=form), self.assertRaises(review.Invalid):
                review.review(form)
        with patch.object(review, "MAX_OVERLAYS", 1):
            with self.assertRaises(review.Invalid):
                review.review(manifest(overlay("one"), overlay("two")))

    def test_no_unexpected_fields(self):
        a = overlay()
        a["notes"] = "synthetic"
        with self.assertRaises(review.Invalid):
            review.review(manifest(a))

    def run_cli(self, raw, *args):
        result = subprocess.run([sys.executable, str(Path(review.__file__)), *args],
                                input=raw, capture_output=True, check=False)
        return result

    def test_cli_status(self):
        for a, status in ((overlay(),0), (overlay(bg={"state":"unknown"}),1),
                          (overlay(fg=opaque(0,0,0)),1)):
            result = self.run_cli(json.dumps(manifest(a)).encode())
            self.assertEqual(result.returncode, status)
            self.assertFalse(result.stderr)
            json.loads(result.stdout)

    def test_cli_malformed_duplicate_and_oversized(self):
        for raw in (b'{"version":1,"version":1}', b'NaN', b'\xff', b'['*1200,
                    b' '* (review.MAX_BYTES+1), b'{"synthetic-private-label":'):
            result = self.run_cli(raw)
            self.assertEqual(result.returncode, 2)
            self.assertFalse(result.stderr)
            self.assertEqual(json.loads(result.stdout)["status"], "invalid_manifest")
            self.assertNotIn(b"synthetic-private-label", result.stdout)

    def test_cli_path_argument_rejected(self):
        result = self.run_cli(b"{}", "forbidden.json")
        self.assertEqual(result.returncode, 2)
        self.assertFalse(result.stdout)


if __name__ == "__main__":
    unittest.main()
