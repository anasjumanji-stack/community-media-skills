import json
import unittest
from review import evaluate, parse, MAX_INPUT


def cue(ident="a", lang="en", start=0, end=2000, count=5):
    return dict(id=ident, language=lang, start_ms=start, end_ms=end, count=count)


def doc(cues=None):
    return {"duration_ms": 12000, "languages": {
        "en": {"count_unit": "word", "max_per_second": 3, "min_exposure_ms": 1000, "min_gap_ms": 80},
        "zh-Hans": {"count_unit": "glyph", "max_per_second": 8, "min_exposure_ms": 1200, "min_gap_ms": 80}
    }, "cues": [cue()] if cues is None else cues}


class ReviewTests(unittest.TestCase):
    def test_clear(self):
        r = evaluate(doc())
        self.assertEqual(r["cues"][0]["count_per_second"], 2.5)
        self.assertFalse(r["text_accuracy_verified"])
        self.assertTrue(r["visual_review_required"])
        self.assertEqual(r["readability_proxy_flagged_cues"], 0)

    def test_rate_limit(self):
        r = evaluate(doc([cue(count=7)]))
        self.assertEqual(r["cues"][0]["readability_proxy_flags"], ["above_rate_limit"])

    def test_exact_threshold_passes(self):
        self.assertEqual(evaluate(doc([cue(count=6)]))["readability_proxy_flagged_cues"], 0)

    def test_short_exposure(self):
        r = evaluate(doc([cue(end=999, count=1)]))
        self.assertEqual(r["cues"][0]["readability_proxy_flags"], ["short_exposure"])

    def test_gap(self):
        r = evaluate(doc([cue(), cue("b", start=2050, end=4050)]))
        self.assertEqual(r["cues"][1]["readability_proxy_flags"], ["short_gap"])

    def test_abutting_zero_gap(self):
        r = evaluate(doc([cue(), cue("b", start=2000, end=4000)]))
        self.assertEqual(r["structural_flagged_cues"], 0)
        self.assertEqual(r["readability_proxy_flagged_cues"], 1)

    def test_nested_collision(self):
        r = evaluate(doc([cue(end=9000), cue("b", start=1000, end=2000),
                          cue("c", start=6000, end=7000)]))
        self.assertEqual(r["structural_flagged_cues"], 2)
        self.assertEqual(r["cues"][-1]["prior_reference_id"], "a")

    def test_parallel_alternate_languages(self):
        r = evaluate(doc([cue(), cue("b", lang="zh-Hans", count=15)]))
        self.assertEqual(r["structural_flagged_cues"], 0)
        self.assertEqual(r["readability_proxy_flagged_cues"], 0)
        self.assertEqual(r["cues"][1]["count_unit"], "glyph")

    def test_same_language_case_alias(self):
        r = evaluate(doc([cue(lang="zh-Hans"), cue("b", lang="zh-hans")]))
        self.assertEqual(r["structural_flagged_cues"], 1)

    def test_invalid_order_and_intervals(self):
        for rows in ([cue("a", start=2000, end=4000), cue("b")], [cue(end=0)],
                     [cue(start=2000, end=1000)], [cue(end=12001)], [cue(start=-1)]):
            with self.assertRaises(ValueError): evaluate(doc(rows))

    def test_duplicate_id(self):
        with self.assertRaises(ValueError): evaluate(doc([cue(), cue()]))

    def test_no_private_text(self):
        d = doc()
        d["cues"][0]["text"] = "forbidden field"
        with self.assertRaises(ValueError): evaluate(d)

    def test_unknown_language(self):
        with self.assertRaises(ValueError): evaluate(doc([cue(lang="ar")]))

    def test_bad_profiles(self):
        for value in (0, True, float("inf"), float("nan"), -1):
            d = doc()
            d["languages"]["en"]["max_per_second"] = value
            with self.assertRaises(ValueError): evaluate(d)

    def test_cue_count_must_be_integer(self):
        for value in (0, 1.3, True, 10001):
            with self.assertRaises(ValueError): evaluate(doc([cue(count=value)]))

    def test_input_limits(self):
        with self.assertRaises(ValueError): parse(b" " * (MAX_INPUT + 1))
        with self.assertRaises(ValueError): evaluate(doc([cue()] * 2001))
        with self.assertRaises(ValueError): parse(b'{"duration_ms":1,"duration_ms":2}')

    def test_json_roundtrip(self):
        self.assertEqual(parse(json.dumps(doc()).encode())["cue_count"], 1)


if __name__ == "__main__":
    unittest.main()
