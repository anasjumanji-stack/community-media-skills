import json
import random
import unittest
from review import evaluate,parse,MAX_INPUT
def span(a,b):return {"start_ms":a,"end_ms":b}
def doc(speech=None,cues=None,limit=500):
    return {"duration_ms":10000,"min_uncovered_review_ms":limit,
            "speech_spans":[span(1000,3000),span(5000,8000)] if speech is None else speech,
            "caption_cues":[span(1100,1500),span(2500,3000),span(5200,7900)] if cues is None else cues}
class ReviewTests(unittest.TestCase):
    def test_internal_hole(self):
        r=evaluate(doc())
        self.assertEqual(r["declared_speech_ms"],5000)
        self.assertEqual(r["uncovered_speech_ms"],1400)
        self.assertEqual(r["long_uncovered_count"],1)
    def test_union_overlaps(self):
        r=evaluate(doc([span(0,3000),span(2000,5000)],[span(0,1000),span(500,2000)]))
        self.assertEqual(r["covered_speech_ms"],2000)
        self.assertEqual(r["uncovered_speech_ms"],3000)
    def test_touching_speech_merges(self):
        r=evaluate(doc([span(0,1000),span(1000,2000)],[],1500))
        self.assertEqual(r["long_uncovered_count"],1)
    def test_cross_speech_silence_not_counted(self):
        r=evaluate(doc([span(0,1000),span(3000,4000)],[span(500,3500)]))
        self.assertEqual(r["covered_speech_ms"],1000)
        self.assertEqual(r["uncovered_speech_ms"],1000)
    def test_all_covered(self):
        r=evaluate(doc(cues=[span(0,10000)]))
        self.assertEqual(r["speech_coverage_fraction"],1)
        self.assertFalse(r["review_flag"])
    def test_no_speech_not_pass(self):
        r=evaluate(doc(speech=[]))
        self.assertIsNone(r["speech_coverage_fraction"])
        self.assertTrue(r["review_flag"])
    def test_threshold_inclusive(self):
        r=evaluate(doc([span(0,500)],[],500))
        self.assertEqual(r["long_uncovered_count"],1)
        r=evaluate(doc([span(0,499)],[],500))
        self.assertEqual(r["long_uncovered_count"],0)
        self.assertEqual(r["uncovered_speech_ms"],499)
    def test_no_cues(self):
        r=evaluate(doc(cues=[]))
        self.assertEqual(r["covered_speech_ms"],0)
    def test_invalid_intervals(self):
        for values in ([span(50,100),span(0,20)],[span(0,0)],[span(-1,100)],[span(0,10001)],[span(True,100)]):
            with self.assertRaises(ValueError):evaluate(doc(values))
    def test_extra_private_field(self):
        d=doc();d["caption_cues"][0]["text"]="not allowed"
        with self.assertRaises(ValueError):evaluate(d)
    def test_caps(self):
        with self.assertRaises(ValueError):parse(b" "*(MAX_INPUT+1))
        with self.assertRaises(ValueError):parse(b'{"speech_spans":[],"speech_spans":[]}')
        with self.assertRaises(ValueError):evaluate(doc([span(0,1)]*2001))
    def test_random_synthetic_discrete_coverage(self):
        rng=random.Random(111)
        for _ in range(100):
            lists=[]
            for n in range(2):
                pairs=[]
                for _ in range(rng.randrange(0,8)):
                    a=rng.randrange(0,50);b=rng.randrange(a+1,51);pairs.append((a,b))
                lists.append([span(a,b) for a,b in sorted(pairs)])
            speech,cues=lists
            s={t for r in speech for t in range(r["start_ms"],r["end_ms"])}
            c={t for r in cues for t in range(r["start_ms"],r["end_ms"])}
            result=evaluate(doc(speech,cues))
            uncovered={t for r in result["uncovered_intervals"] for t in range(r["start_ms"],r["end_ms"])}
            self.assertEqual(uncovered,s-c)
            self.assertEqual(result["covered_speech_ms"],len(s&c))

    def test_roundtrip(self):
        self.assertEqual(parse(json.dumps(doc()).encode()),evaluate(doc()))
        self.assertFalse(evaluate(doc())["audio_reviewed"])
if __name__=="__main__":unittest.main()
