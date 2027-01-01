import json
import unittest
from review import evaluate, parse, MAX_INPUT

def doc():
    return {"shots":[{"id":"shot-1", "layers":[
        {"role":"foreground","depth":.15,"coverage_percent":23,"action":"independent","action_id":"leaves-sway"},
        {"role":"midground","depth":.48,"coverage_percent":60,"action":"independent","action_id":"object-turn"},
        {"role":"background","depth":.92,"coverage_percent":100,"action":"static","action_id":None}
        ], "overlaps":[
        {"layers":["foreground","midground"],"overlap_percent":8,"front":"foreground"},
        {"layers":["foreground","background"],"overlap_percent":23,"front":"foreground"},
        {"layers":["midground","background"],"overlap_percent":60,"front":"midground"}
        ]}]}

def flags(d):
    return [f["flag"] for f in evaluate(d)["shots"][0]["flags"]]

class ReviewTests(unittest.TestCase):
    def test_clear_not_visual_certification(self):
        r = evaluate(doc())
        self.assertEqual(r["flagged_shot_count"], 0)
        self.assertFalse(r["movement_verified"])
        self.assertFalse(r["visual_quality_certified"])

    def test_missing_layer(self):
        d = doc()
        d["shots"][0]["layers"].pop()
        d["shots"][0]["overlaps"] = d["shots"][0]["overlaps"][:1]
        self.assertIn("missing_layer", flags(d))

    def test_depth_inversion(self):
        d = doc()
        d["shots"][0]["layers"][0]["depth"] = .7
        self.assertIn("depth_order_not_strict", flags(d))
        self.assertIn("front_conflicts_with_depth", flags(d))

    def test_same_depth(self):
        d = doc()
        d["shots"][0]["layers"][0]["depth"] = .48
        self.assertIn("depth_order_not_strict", flags(d))

    def test_unknown(self):
        d = doc()
        d["shots"][0]["layers"][0].update(depth=None, coverage_percent=None, action="unknown", action_id=None)
        found = flags(d)
        for flag in ("unknown_depth","unknown_coverage","unknown_action","front_order_unverifiable","overlap_coverage_unverifiable"):
            self.assertIn(flag, found)

    def test_camera_only(self):
        d = doc()
        for l in d["shots"][0]["layers"]:
            l.update(action="camera_only", action_id=None)
        self.assertIn("no_positive_coverage_independent_action_declared", flags(d))

    def test_action_missing_id(self):
        d = doc()
        d["shots"][0]["layers"][0]["action_id"] = None
        self.assertIn("missing_independent_action_id", flags(d))

    def test_zero_coverage_action(self):
        d = doc()
        d["shots"][0]["layers"][0]["coverage_percent"] = 0
        self.assertIn("independent_action_coverage_unknown_or_zero", flags(d))

    def test_overlap_exceeds_coverage(self):
        d = doc()
        d["shots"][0]["overlaps"][0]["overlap_percent"] = 24
        self.assertIn("overlap_exceeds_layer_coverage", flags(d))

    def test_impossible_low_overlap(self):
        d = doc()
        d['shots'][0]['overlaps'][1].update(overlap_percent=0, front=None)
        self.assertIn('overlap_below_projected_area_minimum', flags(d))

    def test_no_overlap_with_null_front(self):
        d = doc()
        d["shots"][0]["overlaps"][0].update(overlap_percent=0, front=None)
        self.assertEqual(flags(d), [])

    def test_front_claim_no_overlap(self):
        d = doc()
        d["shots"][0]["overlaps"][0]["overlap_percent"] = 0
        self.assertIn("front_claimed_without_overlap", flags(d))

    def test_unknown_overlap(self):
        d = doc()
        d["shots"][0]["overlaps"][0].update(overlap_percent=None, front=None)
        self.assertIn("unknown_overlap", flags(d))

    def test_missing_overlap(self):
        d = doc()
        d["shots"][0]["overlaps"].pop()
        self.assertIn("missing_overlap_declaration", flags(d))

    def test_duplicates_rejected(self):
        d = doc()
        d["shots"][0]["layers"][1]["role"] = "foreground"
        with self.assertRaises(ValueError): evaluate(d)
        d = doc()
        d["shots"][0]["overlaps"][1]["layers"] = ["midground","foreground"]
        with self.assertRaises(ValueError): evaluate(d)

    def test_invalid_numeric_and_label(self):
        for val in (-1, 1.1, True, float("nan")):
            d = doc()
            d["shots"][0]["layers"][0]["depth"] = val
            with self.assertRaises(ValueError): evaluate(d)
        d = doc()
        d["shots"][0]["layers"][0]["action_id"] = "../private"
        with self.assertRaises(ValueError): evaluate(d)

    def test_input_cap_and_duplicate_keys(self):
        with self.assertRaises(ValueError): parse(b" "*(MAX_INPUT+1))
        with self.assertRaises(ValueError): parse(b'{"shots":[],"shots":[]}')
        with self.assertRaises(ValueError): evaluate({"shots":doc()["shots"]*401})

    def test_roundtrip(self):
        self.assertEqual(parse(json.dumps(doc()).encode()), evaluate(doc()))

if __name__ == "__main__":
    unittest.main()
