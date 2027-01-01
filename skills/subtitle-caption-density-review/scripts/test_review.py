import json
import unittest
from review import evaluate,parse,MAX_INPUT
def cue(i,a,b): return {"index":i,"start_ms":a,"end_ms":b}
def doc(cues=None):
    return {"duration_ms":10000,"segments":[cue(1,0,5000),cue(2,5000,10000)],
            "cues":[cue(1,500,2000),cue(2,1800,3500),cue(3,4800,6000)] if cues is None else cues,
            "max_occupied_fraction":.75,"rapid_onset_gap_ms":1500,"minimum_rapid_run_cues":3}
class ReviewTests(unittest.TestCase):
    def test_union_clipped(self):
        r=evaluate(doc())
        self.assertEqual(r["segments"][0]["occupied_ms"],3200)
        self.assertEqual(r["segments"][1]["occupied_ms"],1000)
        self.assertEqual(r["segments"][1]["onset_count"],0)
        self.assertAlmostEqual(r["duration_weighted_occupied_fraction"],.42)
    def test_nested_overlap_no_double_count(self):
        self.assertEqual(evaluate(doc([cue(1,0,4000),cue(2,100,200)]))["segments"][0]["occupied_ms"],4000)
    def test_touching(self):
        self.assertEqual(evaluate(doc([cue(1,0,1000),cue(2,1000,2000)]))["segments"][0]["occupied_ms"],2000)
    def test_strict_threshold(self):
        d=doc([cue(1,0,3750)])
        self.assertFalse(evaluate(d)["segments"][0]["occupancy_limit_exceeded"])
        d["cues"][0]["end_ms"]=3751
        self.assertTrue(evaluate(d)["segments"][0]["occupancy_limit_exceeded"])
    def test_rapid_threshold_inclusive(self):
        r=evaluate(doc([cue(1,0,500),cue(2,1500,2000),cue(3,3000,3500)]))
        self.assertEqual(r["segments"][0]["rapid_runs"][0]["cue_indices"],[1,2,3])
    def test_rapid_run_breaks(self):
        r=evaluate(doc([cue(1,0,100),cue(2,1501,1600),cue(3,3000,3500)]))
        self.assertEqual(r["segments"][0]["rapid_runs"],[])
    def test_no_cross_segment_rapid(self):
        r=evaluate(doc([cue(1,4000,4500),cue(2,4500,5000),cue(3,5000,5500)]))
        self.assertEqual(r["flagged_segment_count"],0)
    def test_equal_onsets(self):
        d=doc([cue(1,1000,2000),cue(2,1000,2000),cue(3,1000,2000)])
        d["rapid_onset_gap_ms"]=0
        self.assertEqual(evaluate(d)["segments"][0]["rapid_runs"][0]["max_neighbor_gap_ms"],0)
    def test_empty_cues(self):
        r=evaluate(doc([]))
        self.assertEqual(r["occupied_total_ms"],0)
        self.assertFalse(r["readability_verified"])
    def test_segment_gap(self):
        d=doc([cue(1,0,10000)])
        d["segments"]=[cue(1,1000,2000),cue(2,5000,7000)]
        r=evaluate(d)
        self.assertEqual(r["unreviewed_timeline_ms"],7000)
        self.assertEqual(r["duration_weighted_occupied_fraction"],1)
    def test_overlap_segments_rejected(self):
        d=doc();d["segments"][1]["start_ms"]=4000
        with self.assertRaises(ValueError): evaluate(d)
    def test_invalid_cue_order_and_bounds(self):
        for rows in ([cue(1,50,100),cue(2,0,40)],[cue(1,-1,100)],[cue(1,0,10001)],[cue(1,0,0)]):
            with self.assertRaises(ValueError): evaluate(doc(rows))
    def test_invalid_thresholds(self):
        for key,value in (("max_occupied_fraction",1.1),("max_occupied_fraction",True),("rapid_onset_gap_ms",-1),("minimum_rapid_run_cues",1)):
            d=doc();d[key]=value
            with self.assertRaises(ValueError): evaluate(d)
    def test_caps(self):
        with self.assertRaises(ValueError): parse(b" "*(MAX_INPUT+1))
        with self.assertRaises(ValueError): parse(b'{"cues":[],"cues":[]}')
    def test_roundtrip(self):
        self.assertEqual(parse(json.dumps(doc()).encode()),evaluate(doc()))
if __name__=="__main__": unittest.main()
