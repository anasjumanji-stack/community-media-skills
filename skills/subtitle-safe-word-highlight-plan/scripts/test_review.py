import json
import random
import unittest
from review import evaluate,parse,MAX_INPUT

def token(i,a,b):return {"index":i,"start_ms":a,"end_ms":b}
def doc(tokens=None,count=2):
    return {"duration_ms":5000,"windows":[{"index":1,"start_ms":1000,"end_ms":2000,"expected_token_count":count,
            "tokens":[token(1,1000,1400),token(2,1400,2000)] if tokens is None else tokens}]}
def win(d):return evaluate(d)["windows"][0]
def flags(d):return [x["flag"] for x in win(d)["index_and_containment_flags"]]
class ReviewTests(unittest.TestCase):
    def test_exact_partition(self):
        r=evaluate(doc());self.assertEqual(r["flagged_window_count"],0)
        self.assertEqual(r["windows"][0]["exactly_one_active_ms"],1000)
        self.assertFalse(r["recitation_verified"])
    def test_gap(self):
        r=win(doc([token(1,1000,1300),token(2,1400,2000)]))
        self.assertEqual(r["uncovered_ms"],100)
    def test_overlap(self):
        r=win(doc([token(1,1000,1500),token(2,1400,2000)]))
        self.assertEqual(r["collision_ms"],100)
    def test_nested_three(self):
        r=win(doc([token(1,1000,2000),token(2,1200,1800),token(3,1400,1600)],3))
        self.assertEqual(r["collision_ms"],600)
        self.assertEqual(max(x["active_token_count"] for x in r["activation_exceptions"]),3)
    def test_missing_duplicate_extra(self):
        f=flags(doc([token(1,1000,1400),token(1,1400,1600),token(3,1600,2000)]))
        for flag in ("duplicate_token_index","missing_token_indices","unexpected_token_index"):self.assertIn(flag,f)
    def test_outside_window(self):
        self.assertIn("activation_outside_window",flags(doc([token(1,900,1400),token(2,1400,2000)])))
    def test_input_order(self):
        self.assertIn("token_input_order_reversal",flags(doc([token(2,1400,2000),token(1,1000,1400)])))
    def test_timing_order(self):
        self.assertIn("token_timing_order_reversal",flags(doc([token(1,1400,2000),token(2,1000,1400)])))
    def test_separate_windows_pause(self):
        d=doc();d["windows"].append({"index":2,"start_ms":3000,"end_ms":4000,"expected_token_count":1,"tokens":[token(1,3000,4000)]})
        self.assertEqual(evaluate(d)["flagged_window_count"],0)
    def test_overlapping_windows_rejected(self):
        d=doc();d["windows"].append({"index":2,"start_ms":1900,"end_ms":3000,"expected_token_count":1,"tokens":[]})
        with self.assertRaises(ValueError):evaluate(d)
    def test_empty_tokens(self):self.assertEqual(win(doc([]))["uncovered_ms"],1000)
    def test_bad_schema(self):
        for row in (token(True,1000,2000),token(1,2000,2000),dict(token(1,1000,2000),word="not allowed")):
            with self.assertRaises(ValueError):evaluate(doc([row]))
    def test_caps(self):
        with self.assertRaises(ValueError):parse(b" "*(MAX_INPUT+1))
        with self.assertRaises(ValueError):parse(b'{"windows":[],"windows":[]}')
    def test_random_coverage(self):
        rng=random.Random(1)
        for _ in range(60):
            spans=[]
            for i in range(1,5):
                a=rng.randrange(1000,2000);b=rng.randrange(a+1,2001);spans.append(token(i,a,b))
            r=win(doc(spans,4))
            counts=[sum(t["start_ms"]<=m<t["end_ms"] for t in spans) for m in range(1000,2000)]
            self.assertEqual(r["uncovered_ms"],counts.count(0))
            self.assertEqual(r["exactly_one_active_ms"],counts.count(1))
            self.assertEqual(r["collision_ms"],sum(c>1 for c in counts))
    def test_roundtrip(self):self.assertEqual(parse(json.dumps(doc()).encode()),evaluate(doc()))
if __name__=="__main__":unittest.main()
