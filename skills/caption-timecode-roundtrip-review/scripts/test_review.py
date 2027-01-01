import json
import random
import unittest
from review import evaluate,parse,encode,decode,MAX_INPUT,MAX_MS
def doc(ms=12345,code="00:00:12,345"):
    return {"entries":[{"id":"a","milliseconds":ms,"timecode":code}]}
def flags(ms,code):return evaluate(doc(ms,code))["entries"][0]["flags"]
class ReviewTests(unittest.TestCase):
    def test_exact(self):
        r=evaluate(doc())
        self.assertTrue(r["entries"][0]["exact_roundtrip"])
        self.assertFalse(r["synchronization_verified"])
    def test_zero(self):self.assertEqual(encode(0),"00:00:00,000")
    def test_max(self):
        self.assertEqual(encode(MAX_MS),"99:59:59,999")
        self.assertEqual(decode("99:59:59,999"),MAX_MS)
    def test_carries(self):
        self.assertEqual(encode(59999),"00:00:59,999")
        self.assertEqual(encode(60000),"00:01:00,000")
        self.assertEqual(encode(3599999),"00:59:59,999")
        self.assertEqual(encode(3600000),"01:00:00,000")
    def test_overflow(self):self.assertIn("two_digit_hours_overflow",flags(MAX_MS+1,"99:59:59,999"))
    def test_negative(self):self.assertIn("negative_milliseconds",flags(-1,"00:00:00,000"))
    def test_bad_fields(self):
        for code in ("00:60:00,000","00:00:60,000","00:00:00.000","0:00:00,000","100:00:00,000","00:00:00,00"," 00:00:00,000"):
            self.assertIn("invalid_canonical_timecode",flags(0,code))
    def test_mismatch(self):
        r=evaluate(doc(1,"00:00:00,002"))["entries"][0]
        self.assertEqual(r["decoded_milliseconds"],2)
        self.assertIn("paired_representation_mismatch",r["flags"])
    def test_random_roundtrip(self):
        rng=random.Random(6)
        for _ in range(1000):
            ms=rng.randrange(MAX_MS+1)
            self.assertEqual(decode(encode(ms)),ms)
    def test_bad_schema(self):
        for value in (True,12.5,None,10**12+1):
            with self.assertRaises(ValueError):evaluate(doc(value))
    def test_duplicate_id(self):
        d=doc();d["entries"]*=2
        with self.assertRaises(ValueError):evaluate(d)
    def test_caps(self):
        with self.assertRaises(ValueError):parse(b" "*(MAX_INPUT+1))
        with self.assertRaises(ValueError):parse(b'{"entries":[],"entries":[]}')
    def test_roundtrip(self):self.assertEqual(parse(json.dumps(doc()).encode()),evaluate(doc()))
if __name__=="__main__":unittest.main()
