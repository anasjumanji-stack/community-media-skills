import json
import random
import unittest
from review import evaluate,parse,MAX_INPUT

def span(a,b):return {"start_ms":a,"end_ms":b}
def classified(a,b,tag="intended_pause",status="reviewed"):
    return {**span(a,b),"tag":tag,"review_status":status}
def doc(cues=None,classes=None):
    return {"duration_ms":100,"caption_cues":[span(20,40),span(60,80)] if cues is None else cues,
            "classifications":[classified(0,20),classified(40,60),classified(80,100)] if classes is None else classes}
class ReviewTests(unittest.TestCase):
    def test_complete_not_verified(self):
        r=evaluate(doc());self.assertTrue(r["partition_complete"]);self.assertFalse(r["review_flag"])
        self.assertFalse(r["classification_truth_verified"])
    def test_subdivide(self):
        self.assertTrue(evaluate(doc(classes=[classified(0,10),classified(10,20),classified(40,60),classified(80,100)]))["partition_complete"])
    def test_missing_leading(self):
        r=evaluate(doc(classes=[classified(40,60),classified(80,100)]));self.assertEqual(r["unclassified_gap_ms"],20)
    def test_overlap(self):
        r=evaluate(doc(classes=[classified(0,20),classified(10,20),classified(40,60),classified(80,100)]))
        self.assertEqual(r["overlapping_gap_classification_ms"],10)
    def test_annotation_on_caption(self):
        r=evaluate(doc(classes=[classified(0,25),classified(40,60),classified(80,100)]))
        self.assertEqual(r["classification_on_caption_ms"],5)
    def test_overlapping_cues_union(self):
        r=evaluate(doc(cues=[span(20,40),span(30,50)],classes=[classified(0,20),classified(50,100)]))
        self.assertTrue(r["partition_complete"]);self.assertEqual(r["caption_free_ms"],70)
    def test_speech_tag_followup(self):
        r=evaluate(doc(classes=[classified(0,20,"speech"),classified(40,60),classified(80,100)]))
        self.assertTrue(r["partition_complete"]);self.assertTrue(r["review_flag"])
    def test_pending_unknown(self):
        r=evaluate(doc(classes=[classified(0,20,"unknown","pending"),classified(40,60),classified(80,100)]))
        self.assertEqual(len(r["classification_followups"][0]["flags"]),2)
    def test_no_cues_full_classification(self):
        self.assertTrue(evaluate(doc([], [classified(0,100)]))["partition_complete"])
    def test_no_gaps_no_labels(self):
        self.assertTrue(evaluate(doc([span(0,100)], []))["partition_complete"])
    def test_invalid_values(self):
        for rows in ([classified(0,20,"wrong")],[classified(20,30),classified(0,5)],[classified(0,101)], [classified(True,5)]):
            with self.assertRaises(ValueError):evaluate(doc(classes=rows))
    def test_caps(self):
        with self.assertRaises(ValueError):parse(b" "*(MAX_INPUT+1))
        with self.assertRaises(ValueError):parse(b'{"caption_cues":[],"caption_cues":[]}')
    def test_random_discrete_partition(self):
        rng=random.Random(7)
        for _ in range(60):
            lists=[]
            for n in range(2):
                ranges=[]
                for j in range(rng.randrange(0,8)):
                    a=rng.randrange(100);b=rng.randrange(a+1,101);ranges.append((a,b))
                lists.append(sorted(ranges))
            c,l=lists
            result=evaluate(doc([span(*r) for r in c],[classified(*r) for r in l]))
            occupied=[any(a<=i<b for a,b in c) for i in range(100)]
            labels=[sum(a<=i<b for a,b in l) for i in range(100)]
            self.assertEqual(result["unclassified_gap_ms"],sum(not a and not b for a,b in zip(occupied,labels)))
            self.assertEqual(result["overlapping_gap_classification_ms"],sum(not a and b>1 for a,b in zip(occupied,labels)))
            self.assertEqual(result["classification_on_caption_ms"],sum(a and bool(b) for a,b in zip(occupied,labels)))
    def test_roundtrip(self):self.assertEqual(parse(json.dumps(doc()).encode()),evaluate(doc()))
if __name__=="__main__":unittest.main()
