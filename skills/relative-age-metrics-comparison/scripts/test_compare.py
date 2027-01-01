import json
import unittest
from compare import evaluate, parse, MAX_INPUT


def row(ident, age=100, views=100, shares=5, watch=12, skip=30):
    return dict(id=ident, age_seconds=age, views=views, shares=shares,
                watch_seconds=watch, skip_percent=skip)


def doc(a=None, b=None, tolerance=10):
    return {"age_tolerance_seconds": tolerance, "pairs": [
        {"baseline": a or row("a"), "candidate": b or row("b")}]}


def summary(result, metric):
    return result["paired_equal_weight_deltas"][metric]


class CompareTests(unittest.TestCase):
    def test_rates(self):
        r = evaluate(doc(row("a", views=200, shares=4), row("b", views=400, shares=6)))
        self.assertAlmostEqual(summary(r, "shares_per_100_views")["mean_delta"], -.5)

    def test_zero_shares(self):
        r = evaluate(doc(row("a", shares=0), row("b", shares=1)))
        self.assertEqual(summary(r, "shares_per_100_views")["mean_delta"], 1)

    def test_zero_views(self):
        r = evaluate(doc(row("a", views=0), row("b")))
        self.assertIsNone(summary(r, "shares_per_100_views")["mean_delta"])

    def test_null_counts(self):
        for kwargs in ({"views": None}, {"shares": None}):
            self.assertIsNone(summary(evaluate(doc(row("a", **kwargs))), "shares_per_100_views")["mean_delta"])

    def test_watch_and_skip(self):
        r = evaluate(doc(row("a", watch=8, skip=35), row("b", watch=12, skip=25)))
        self.assertEqual(summary(r, "watch_seconds")["mean_delta"], 4)
        self.assertEqual(summary(r, "skip_percent")["mean_delta"], -10)

    def test_metric_pairwise_availability(self):
        r = evaluate(doc(row("a", watch=None, skip=0), row("b", watch=20, skip=10)))
        self.assertEqual(summary(r, "watch_seconds")["missing_pairs"], 1)
        self.assertIsNone(summary(r, "watch_seconds")["mean_delta"])
        self.assertEqual(summary(r, "skip_percent")["mean_delta"], 10)

    def test_matched_boundary(self):
        self.assertEqual(evaluate(doc(row("a", age=100), row("b", age=110)))["matched_pair_count"], 1)

    def test_age_exclusion(self):
        r = evaluate(doc(row("a", age=100), row("b", age=111)))
        self.assertEqual(r["excluded_pair_count"], 1)
        self.assertEqual(r["matched_pair_count"], 0)
        self.assertIsNone(summary(r, "watch_seconds")["mean_delta"])

    def test_equal_weight_not_pooled(self):
        d = doc(row("a", views=10, shares=0), row("b", views=10, shares=1))
        d["pairs"].append({"baseline": row("c", views=1000, shares=100),
                           "candidate": row("d", views=1000, shares=100)})
        self.assertEqual(summary(evaluate(d), "shares_per_100_views")["mean_delta"], 5)

    def test_no_reused_id(self):
        with self.assertRaises(ValueError): evaluate(doc(row("a"), row("a")))

    def test_invalid_value_bounds(self):
        for kwargs in ({"views": -1}, {"shares": True}, {"skip": 101}, {"watch": float("inf")},
                       {"age": True}, {"age": -3}, {"views": 10**13}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                evaluate(doc(row("a", **kwargs)))

    def test_unknown_missing_fields(self):
        d = doc()
        del d["pairs"][0]["baseline"]["skip_percent"]
        with self.assertRaises(ValueError): evaluate(d)
        d = doc()
        d["extra"] = 4
        with self.assertRaises(ValueError): evaluate(d)

    def test_duplicate_key_and_nan(self):
        for raw in (b'{"pairs": [], "pairs": []}', b'{"pairs": NaN}'):
            with self.assertRaises(ValueError): parse(raw)

    def test_input_size_cap(self):
        with self.assertRaises(ValueError): parse(b" " * (MAX_INPUT + 1))

    def test_pair_cap_and_empty(self):
        for count in (0, 201):
            d = doc()
            d["pairs"] = d["pairs"] * count
            if count == 0: d["pairs"] = []
            with self.assertRaises(ValueError): evaluate(d)

    def test_id_validation(self):
        with self.assertRaises(ValueError): evaluate(doc(row("../credential")))

    def test_json_round_trip(self):
        r = parse(json.dumps(doc()).encode())
        self.assertEqual(r["matched_pair_count"], 1)
        self.assertEqual(r["excluded_pair_count"], 0)


if __name__ == "__main__":
    unittest.main()
