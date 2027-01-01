import json
import unittest
from review import evaluate,parse,MAX_INPUT

def doc():
    return {"duration_ms":9000,"expected_word_count":3,"max_word_gap_ms":4000,"max_cue_gap_ms":2000,
            "cues":[{"index":1,"start_ms":0,"end_ms":2500,"expected_word_count":2},
                    {"index":2,"start_ms":4000,"end_ms":8000,"expected_word_count":1}],
            "words":[{"index":1,"cue_index":1,"start_ms":100,"end_ms":700},
                     {"index":2,"cue_index":1,"start_ms":900,"end_ms":1500},
                     {"index":3,"cue_index":2,"start_ms":4100,"end_ms":4700}]}

def flags(d):
    return [v["flag"] for v in evaluate(d)["structural_flags"]]

def gaps(d):
    return [v["flag"] for v in evaluate(d)["gap_review_flags"]]

class ReviewTests(unittest.TestCase):
    def test_clear_not_certified(self):
        r=evaluate(doc())
        self.assertTrue(r["manifest_unflagged"])
        self.assertFalse(r["real_synchronization_verified"])
        self.assertFalse(r["audio_reviewed"])

    def test_missing(self):
        d=doc();d["words"].pop()
        self.assertIn("missing_expected_words",flags(d))
        self.assertIn("cue_word_count_mismatch",flags(d))

    def test_empty_words(self):
        d=doc();d["words"]=[]
        self.assertEqual(evaluate(d)["unique_word_count"],0)
        self.assertIn("missing_expected_words",flags(d))

    def test_duplicate(self):
        d=doc();d["words"].append(d["words"][-1])
        self.assertIn("duplicate_word_index",flags(d))

    def test_extra_index(self):
        d=doc();d["words"][-1]["index"]=4
        self.assertIn("unexpected_word_index",flags(d))

    def test_unknown_cue(self):
        d=doc();d["words"][-1]["cue_index"]=4
        self.assertIn("unknown_cue_reference",flags(d))

    def test_cue_containment(self):
        d=doc();d["words"][1]["end_ms"]=2501
        self.assertIn("word_outside_assigned_cue",flags(d))

    def test_touching_boundaries(self):
        d=doc();d["words"][1]["start_ms"]=700
        self.assertNotIn("word_overlap",flags(d))

    def test_nested_overlap(self):
        d=doc();d["words"][0]["end_ms"]=5000
        self.assertEqual(flags(d).count("word_overlap"),2)

    def test_cue_overlap(self):
        d=doc();d["cues"][0]["end_ms"]=4500
        self.assertIn("cue_overlap",flags(d))

    def test_gaps_separate(self):
        d=doc();d.update(max_word_gap_ms=100,max_cue_gap_ms=100)
        self.assertEqual(flags(d),[])
        self.assertIn("cue_long_gap",gaps(d))
        self.assertIn("word_long_gap",gaps(d))

    def test_input_and_time_order(self):
        d=doc();d["words"][0],d["words"][1]=d["words"][1],d["words"][0]
        self.assertIn("word_input_order_reversal",flags(d))
        d=doc();d["words"][1]["start_ms"]=50
        self.assertIn("word_time_order_reversal",flags(d))

    def test_reversed_disjoint_not_fake_overlap(self):
        d=doc();d["words"][0].update(start_ms=900,end_ms=1200);d["words"][1].update(start_ms=100,end_ms=700)
        self.assertIn("word_time_order_reversal",flags(d))
        self.assertNotIn("word_overlap",flags(d))

    def test_cue_counts_wrong_total(self):
        d=doc();d["cues"][0]["expected_word_count"]=1
        with self.assertRaises(ValueError): evaluate(d)

    def test_zero_word_cue_valid(self):
        d=doc()
        d["cues"].append({"index":3,"start_ms":8000,"end_ms":9000,"expected_word_count":0})
        self.assertTrue(evaluate(d)["manifest_unflagged"])

    def test_no_text_or_bad_times(self):
        d=doc();d["words"][0]["text"]="private"
        with self.assertRaises(ValueError): evaluate(d)
        for value in (-1,True,1.5,9001):
            d=doc();d["words"][0]["start_ms"]=value
            with self.assertRaises(ValueError): evaluate(d)

    def test_caps_and_duplicate_keys(self):
        with self.assertRaises(ValueError): parse(b" "*(MAX_INPUT+1))
        with self.assertRaises(ValueError): parse(b'{"words":[],"words":[]}')
        d=doc();d["words"]=[d["words"][0]]*5001
        with self.assertRaises(ValueError): evaluate(d)

    def test_roundtrip(self):
        self.assertEqual(evaluate(doc()),parse(json.dumps(doc()).encode()))

if __name__=="__main__":
    unittest.main()
