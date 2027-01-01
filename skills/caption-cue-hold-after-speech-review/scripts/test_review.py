import json
import unittest
from review import evaluate,parse,MAX_INPUT
def doc(s=1500,c=1700,**kwargs):
    d={"duration_ms":10000,"max_early_ms":100,"min_hold_ms":100,"max_hold_ms":900,
       "expected_cue_ids":["cue-1"],"matches":[{"id":"cue-1","speech_end_ms":s,"caption_end_ms":c}]}
    d.update(kwargs);return d
def result(s,c,**kwargs):return evaluate(doc(s,c,**kwargs))["matches"][0]
class ReviewTests(unittest.TestCase):
    def test_positive(self):
        r=evaluate(doc());self.assertFalse(r["review_flag"]);self.assertFalse(r["subtitle_sync_verified"])
        self.assertEqual(r["matches"][0]["signed_caption_hold_ms"],200)
    def test_early_exact_boundary(self):self.assertEqual(result(1000,900)["flags"],[])
    def test_early_excess(self):self.assertIn("early_departure_exceeds_tolerance",result(1000,899)["flags"])
    def test_short_hold(self):self.assertIn("hold_shorter_than_minimum",result(1000,1099)["flags"])
    def test_hold_bounds(self):
        for delta in (100,900):self.assertEqual(result(1000,1000+delta)["flags"],[])
        self.assertIn("hold_longer_than_maximum",result(1000,1901)["flags"])
    def test_zero_hold(self):
        self.assertEqual(result(1000,1000,min_hold_ms=0)["flags"],[])
    def test_unknown(self):
        r=result(None,1000)
        self.assertIsNone(r["signed_caption_hold_ms"]);self.assertIn("speech_end_unknown",r["flags"])
        self.assertIn("caption_end_unknown",result(1000,None)["flags"])
    def test_missing_match(self):self.assertEqual(evaluate(doc(matches=[]))["missing_cue_ids"],["cue-1"])
    def test_unexpected(self):
        d=doc(expected_cue_ids=["other"])
        r=evaluate(d);self.assertTrue(r["review_flag"]);self.assertIn("unexpected_cue_match",r["matches"][0]["flags"])
    def test_duplicate_ids(self):
        d=doc();d["matches"]*=2
        with self.assertRaises(ValueError):evaluate(d)
        with self.assertRaises(ValueError):evaluate(doc(expected_cue_ids=["cue-1","cue-1"]))
    def test_thresholds_and_bounds(self):
        for d in (doc(max_hold_ms=10),doc(max_early_ms=-1),doc(s=True),doc(c=10001)):
            with self.assertRaises(ValueError):evaluate(d)
    def test_no_text(self):
        d=doc();d["matches"][0]["text"]="not allowed"
        with self.assertRaises(ValueError):evaluate(d)
    def test_caps(self):
        with self.assertRaises(ValueError):parse(b" "*(MAX_INPUT+1))
        with self.assertRaises(ValueError):parse(b'{"matches":[],"matches":[]}')
    def test_roundtrip(self):self.assertEqual(parse(json.dumps(doc()).encode()),evaluate(doc()))
if __name__=="__main__":unittest.main()
