import json
import unittest
from review import evaluate,parse,MAX_INPUT
def doc(start=2000,end=4000,allow=False,guard=150):
    return {"duration_ms":10000,"boundaries":[{"index":1,"time_ms":3000,"allow_crossing":allow,"guard_ms":guard}],
            "cues":[{"index":1,"start_ms":start,"end_ms":end}]}
class ReviewTests(unittest.TestCase):
    def test_crossing(self):
        self.assertEqual(evaluate(doc())["boundaries"][0]["disallowed_crossing_count"],1)
    def test_allowed_crossing(self):
        r=evaluate(doc(allow=True))
        self.assertEqual(r["review_flag_count"],0)
        self.assertTrue(r["boundaries"][0]["crossing_cues"][0]["allowed"])
    def test_abutting_not_crossing(self):
        for a,b in ((1000,3000),(3000,5000)):
            self.assertEqual(evaluate(doc(a,b))["review_flag_count"],0)
    def test_guard_inclusive(self):
        r=evaluate(doc(1000,2850))
        self.assertEqual(r["boundaries"][0]["near_cut_edges"][0]["relative_ms"],-150)
        self.assertEqual(evaluate(doc(1000,2849))["review_flag_count"],0)
    def test_guard_zero(self):
        self.assertEqual(evaluate(doc(2999,4000,True,0))["review_flag_count"],0)
    def test_cross_and_edge(self):
        self.assertEqual(evaluate(doc(2900,3100))["review_flag_count"],3)
    def test_multiple_cuts(self):
        d=doc(1000,9000)
        d["boundaries"].append({"index":2,"time_ms":6000,"allow_crossing":True,"guard_ms":0})
        self.assertEqual(evaluate(d)["review_flag_count"],1)
    def test_detail_cap_counts_preserved(self):
        d=doc(2900,3100);d["cues"]=[{"index":i,"start_ms":2900,"end_ms":3100} for i in range(1,101)]
        result=evaluate(d);b=result["boundaries"][0]
        self.assertEqual(result["review_flag_count"],300)
        self.assertEqual(b["crossing_details_omitted"],50)
        self.assertEqual(b["near_cut_details_omitted"],150)

    def test_no_cues(self):
        d=doc();d["cues"]=[]
        self.assertEqual(evaluate(d)["review_flag_count"],0)
    def test_bad_boundary(self):
        for key,value in (("time_ms",0),("time_ms",10000),("allow_crossing",1),("guard_ms",-1),("index",2)):
            d=doc();d["boundaries"][0][key]=value
            with self.assertRaises(ValueError): evaluate(d)
    def test_invalid_cue(self):
        for start,end in ((-1,3000),(3000,3000),(0,10001),(True,3000)):
            with self.assertRaises(ValueError): evaluate(doc(start,end))
    def test_unknown_content_field(self):
        d=doc();d["cues"][0]["text"]="not allowed"
        with self.assertRaises(ValueError): evaluate(d)
    def test_order(self):
        d=doc();d["cues"].append({"index":2,"start_ms":1000,"end_ms":2000})
        with self.assertRaises(ValueError): evaluate(d)
    def test_caps(self):
        with self.assertRaises(ValueError): parse(b" "*(MAX_INPUT+1))
        with self.assertRaises(ValueError): parse(b'{"cues":[],"cues":[]}')
    def test_roundtrip_and_limits(self):
        self.assertEqual(parse(json.dumps(doc()).encode()),evaluate(doc()))
        self.assertFalse(evaluate(doc())["actual_video_reviewed"])
if __name__=="__main__": unittest.main()
