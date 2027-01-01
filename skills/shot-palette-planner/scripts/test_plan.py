import json
import unittest
from plan import evaluate, parse, encode, decode, contrast, MAX_INPUT

def doc(**kwargs):
    d = dict(base="#94745C", accent="#DC9D42", sky="#B7D1F0", caption="#FFFFFF",
             sky_mix=.18, shadow_strength=.45, highlight_strength=.25, minimum_caption_contrast=4.5)
    d.update(kwargs)
    return d

class PlanTests(unittest.TestCase):
    def test_hex_roundtrip(self):
        for value in ("#FFFFFF", "#000000", "#808080", "#F1D00A", "#010203", "#0A0B0C"):
            self.assertEqual(encode(decode(value)), value)

    def test_linear_half_black_white(self):
        r = evaluate(doc(base="#000000", sky="#FFFFFF", sky_mix=.5))
        self.assertEqual(r["base"]["midtone"], "#BCBCBC")

    def test_zero_strength(self):
        r = evaluate(doc(sky_mix=0, shadow_strength=0, highlight_strength=0))
        self.assertEqual(set(r["base"].values()), {"#94745C"})
        self.assertEqual(set(r["accent"].values()), {"#DC9D42"})

    def test_full_strengths(self):
        r = evaluate(doc(shadow_strength=1, highlight_strength=1))
        self.assertEqual(r["base"]["shadow"], "#000000")
        self.assertEqual(r["base"]["highlight"], "#FFFFFF")
        self.assertEqual(r["accent"]["shadow"], "#000000")

    def test_ambient_distinct_reference(self):
        self.assertEqual(evaluate(doc(sky_mix=0))["ambient"], "#B7D1F0")
        self.assertEqual(evaluate(doc(sky_mix=1))["ambient"], "#94745C")

    def test_full_sky_mix(self):
        r = evaluate(doc(sky_mix=1))
        self.assertEqual(r["base"]["midtone"], "#B7D1F0")
        self.assertEqual(r["accent"]["midtone"], "#B7D1F0")

    def test_luminance_ordering(self):
        r = evaluate(doc())["relative_luminance"]
        for k in ("base", "accent"):
            self.assertLess(r[k+".shadow"], r[k+".midtone"])
            self.assertLess(r[k+".midtone"], r[k+".highlight"])

    def test_contrast_extremes(self):
        self.assertAlmostEqual(contrast("#FFFFFF", "#000000"), 21)
        self.assertEqual(contrast("#ABCDEF", "#ABCDEF"), 1)

    def test_caption_threshold(self):
        r = evaluate(doc(shadow_strength=1, highlight_strength=1))
        e = {x["swatch"]: x for x in r["caption_uniform_swatch_estimates"]}
        self.assertTrue(e["base.shadow"]["meets_selected_threshold"])
        self.assertFalse(e["base.highlight"]["meets_selected_threshold"])

    def test_optional_caption(self):
        r = evaluate(doc(caption=None))
        self.assertEqual(r["caption_uniform_swatch_estimates"], [])
        self.assertFalse(r["caption_readability_certified"])

    def test_invalid_color(self):
        for value in ("red", "#fff", "#11223344", "#FFFFFG", 0):
            with self.assertRaises(ValueError): evaluate(doc(base=value))

    def test_invalid_numbers(self):
        for value in (-1, 1.1, float("inf"), float("nan"), True):
            with self.assertRaises(ValueError): evaluate(doc(sky_mix=value))
        with self.assertRaises(ValueError): evaluate(doc(minimum_caption_contrast=22))

    def test_strict_keys(self):
        with self.assertRaises(ValueError): evaluate(doc(extra="not allowed"))
        d = doc()
        del d["base"]
        with self.assertRaises(ValueError): evaluate(d)

    def test_deterministic(self):
        self.assertEqual(evaluate(doc()), evaluate(doc()))
        self.assertFalse(evaluate(doc())["actual_footage_reviewed"])

    def test_input_cap_and_duplicate_keys(self):
        with self.assertRaises(ValueError): parse(b" " * (MAX_INPUT + 1))
        with self.assertRaises(ValueError): parse(b'{"sky":"#FFFFFF","sky":"#000000"}')

    def test_json_roundtrip(self):
        self.assertEqual(parse(json.dumps(doc()).encode()), evaluate(doc()))

if __name__ == "__main__":
    unittest.main()
