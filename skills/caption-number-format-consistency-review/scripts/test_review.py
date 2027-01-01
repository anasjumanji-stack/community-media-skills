import json
import unittest
from review import normalize,evaluate,parse,MAX_INPUT
def token(v,d=".",g=","):return {"token":v,"decimal_mark":d,"group_mark":g}
def doc(a=None,b=None):
    return {"pairs":[{"id":"cue-1","source":[token("1,234.50")] if a is None else a,
    "candidate":[token("١٬٢٣٤٫٥٠","٫","٬")] if b is None else b}]}
class ReviewTests(unittest.TestCase):
    def test_arabic_equal(self):
        r=evaluate(doc());self.assertEqual(r["flagged_cue_count"],0)
        self.assertEqual(r["pairs"][0]["positions"][0]["source_normalized"],"1234.5")
        self.assertFalse(r["linguistic_accuracy_verified"])
    def test_eastern_arabic(self):self.assertEqual(normalize(token("۱۲۳٫۴۰","٫","٬")),"123.4")
    def test_negative_zero(self):
        self.assertEqual(normalize(token("−٠٫٠٠","٫",None)),"0")
        self.assertEqual(normalize(token("+000.10")),"0.1")
    def test_decimal_comma(self):self.assertEqual(normalize(token("1.234,5",",",".")),"1234.5")
    def test_group_spaces(self):
        for sep in (" ","\u202f"):self.assertEqual(normalize(token("1"+sep+"234",".",sep)),"1234")
    def test_bad_grouping(self):
        for v in ("12,34","1,,234","1234,567","1,234,56","1.2,3","1."):
            self.assertIsNone(normalize(token(v)))
    def test_undeclared_mark(self):self.assertIsNone(normalize(token("1,500",None,None)))
    def test_bad_equal_marks(self):
        with self.assertRaises(ValueError):normalize(token("1.2",".","."))
    def test_mismatch(self):
        r=evaluate(doc(b=[token("1235.50")]))
        self.assertIn("numeric_value_mismatch",r["pairs"][0]["positions"][0]["flags"])
    def test_missing_position(self):
        self.assertEqual(evaluate(doc(b=[]))["pairs"][0]["positions"][0]["flags"],["candidate_position_missing"])
    def test_invalid_content(self):
        for v in ("$5","5%","3e4","one","5\n"):
            with self.assertRaises(ValueError):normalize(token(v))
    def test_large_exact_values(self):
        self.assertEqual(normalize(token("9"*60,None,None)),"9"*60)
    def test_duplicate_ids_and_caps(self):
        d=doc();d["pairs"]*=2
        with self.assertRaises(ValueError):evaluate(d)
        with self.assertRaises(ValueError):parse(b" "*(MAX_INPUT+1))
        with self.assertRaises(ValueError):parse(b'{"pairs":[],"pairs":[]}')
    def test_roundtrip(self):self.assertEqual(parse(json.dumps(doc()).encode()),evaluate(doc()))
if __name__=="__main__":unittest.main()
