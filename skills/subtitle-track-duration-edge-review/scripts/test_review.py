import json
import unittest
from review import evaluate,parse,MAX_INPUT
def doc(first=1250,last=8300,count=12,**kwargs):
    d={"duration_ms":10000,"allowed_window":{"start_ms":1000,"end_ms":9000},
       "max_leading_gap_ms":500,"max_trailing_gap_ms":1000,
       "tracks":[{"id":"a","cue_count":count,"first_start_ms":first,"last_end_ms":last}]}
    d.update(kwargs);return d
def flags(*args,**kwargs):return evaluate(doc(*args,**kwargs))["tracks"][0]["flags"]
class ReviewTests(unittest.TestCase):
    def test_clear(self):
        r=evaluate(doc());self.assertEqual(r["flagged_track_count"],0)
        self.assertFalse(r["actual_track_inspected"])
    def test_exact_allowed_edges(self):self.assertEqual(flags(1000,9000),[])
    def test_exact_gap_limit(self):self.assertEqual(flags(1500,8000),[])
    def test_long_lead_tail(self):
        self.assertIn("leading_gap_exceeds_limit",flags(1501,8300))
        self.assertIn("trailing_gap_exceeds_limit",flags(1250,7999))
    def test_early_and_late(self):
        f=flags(999,9001);self.assertIn("first_start_before_allowed_window",f);self.assertIn("last_end_after_allowed_window",f)
    def test_entirely_outside(self):
        self.assertIn("first_start_at_or_after_window_end",flags(9000,9500))
        self.assertIn("last_end_at_or_before_window_start",flags(100,1000))
    def test_unknown_endpoint(self):
        self.assertIn("first_endpoint_unknown",flags(None,8300))
        self.assertIn("last_endpoint_unknown",flags(1250,None))
    def test_empty_track(self):
        self.assertEqual(flags(None,None,0),["empty_track"])
        self.assertIn("empty_track_has_endpoint_claim",flags(1250,8300,0))
    def test_nonpositive_span(self):
        self.assertIn("edge_span_nonpositive",flags(2000,2000))
        self.assertIn("edge_span_nonpositive",flags(3000,2000))
    def test_bad_values(self):
        for d in (doc(first=-1),doc(last=10001),doc(count=True),doc(allowed_window={"start_ms":5,"end_ms":5})):
            with self.assertRaises(ValueError):evaluate(d)
    def test_multiple_tracks(self):
        d=doc();d["tracks"].append({"id":"b","cue_count":0,"first_start_ms":None,"last_end_ms":None})
        self.assertEqual(evaluate(d)["flagged_track_count"],1)
    def test_duplicate_and_caps(self):
        d=doc();d["tracks"]*=2
        with self.assertRaises(ValueError):evaluate(d)
        with self.assertRaises(ValueError):parse(b" "*(MAX_INPUT+1))
        with self.assertRaises(ValueError):parse(b'{"tracks":[],"tracks":[]}')
    def test_roundtrip(self):self.assertEqual(parse(json.dumps(doc()).encode()),evaluate(doc()))
if __name__=="__main__":unittest.main()
