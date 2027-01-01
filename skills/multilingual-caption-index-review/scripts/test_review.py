import json
import unittest
from review import evaluate,parse,MAX_INPUT
def cue(i,status="reviewed"):return {"id":i,"review_status":status}
def doc(cues=None):
    return {"reference_language":"en","reference_cue_ids":["c1","c2","c3"],
            "tracks":[{"language":"ru","cues":[cue("c1"),cue("c2"),cue("c3")] if cues is None else cues}]}
class ReviewTests(unittest.TestCase):
    def test_clear_not_verified(self):
        r=evaluate(doc())
        self.assertEqual(r["flagged_track_count"],0)
        self.assertFalse(r["translation_quality_verified"])
        self.assertFalse(r["review_evidence_verified"])
    def test_missing(self):
        self.assertEqual(evaluate(doc([cue("c1"),cue("c3")]))["tracks"][0]["missing_ids"],["c2"])
    def test_empty_track(self):
        self.assertEqual(evaluate(doc([]))["tracks"][0]["missing_ids"],["c1","c2","c3"])
    def test_extra(self):
        r=evaluate(doc([cue("c1"),cue("extra"),cue("c2"),cue("c3")]))["tracks"][0]
        self.assertEqual(r["extra_ids"],["extra"])
        self.assertFalse(r["order_drift"])
    def test_duplicate(self):
        r=evaluate(doc([cue("c1"),cue("c2"),cue("c2"),cue("c3")]))["tracks"][0]
        self.assertEqual(r["duplicate_ids"],["c2"])
        self.assertFalse(r["declared_translation_review_complete"])
    def test_order(self):
        r=evaluate(doc([cue("c2"),cue("c1"),cue("c3")]))["tracks"][0]
        self.assertTrue(r["order_drift"])
    def test_missing_order_kept(self):
        self.assertFalse(evaluate(doc([cue("c1"),cue("c3")]))["tracks"][0]["order_drift"])
    def test_declared_review_status(self):
        r=evaluate(doc([cue("c1","pending"),cue("c2","unknown"),cue("c3","rejected")]))["tracks"][0]
        self.assertTrue(r["index_coverage_complete"])
        self.assertEqual(len(r["declared_nonreviewed"]),3)
        self.assertFalse(r["declared_translation_review_complete"])
    def test_multiple_languages(self):
        d=doc();d["tracks"].append({"language":"zh-Hans","cues":[cue("c1"),cue("c2"),cue("c3")]})
        self.assertEqual(evaluate(d)["target_track_count"],2)
    def test_duplicate_reference(self):
        d=doc();d["reference_cue_ids"].append("c1")
        with self.assertRaises(ValueError):evaluate(d)
    def test_case_duplicate_language(self):
        d=doc();d["tracks"].append({"language":"RU","cues":[]})
        with self.assertRaises(ValueError):evaluate(d)
    def test_invalid_status_id_or_contents(self):
        for row in (cue("../private"),cue("c1",True),dict(cue("c1"),text="not allowed")):
            with self.assertRaises(ValueError):evaluate(doc([row]))
    def test_caps(self):
        with self.assertRaises(ValueError):parse(b" "*(MAX_INPUT+1))
        with self.assertRaises(ValueError):parse(b'{"tracks":[],"tracks":[]}')
        with self.assertRaises(ValueError):evaluate(doc([cue("c1")]*2001))
    def test_roundtrip(self):
        self.assertEqual(parse(json.dumps(doc()).encode()),evaluate(doc()))
if __name__=="__main__":unittest.main()
