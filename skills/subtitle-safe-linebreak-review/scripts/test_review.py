from decimal import Decimal
import json
import unittest
from review import evaluate,parse,MAX_INPUT
def doc(**kwargs):
    row={"id":"a","word_widths_px":[80,120,100,70],"gap_widths_px":[10,12,10],
         "break_after_word_indices":[2],"safe_width_px":240,"max_lines":2}
    row.update(kwargs);return {"captions":[row]}
def report(**kwargs):return evaluate(doc(**kwargs))["captions"][0]
class ReviewTests(unittest.TestCase):
    def test_gap_excluded_at_break(self):
        r=report()
        self.assertEqual([x["estimated_width_px"] for x in r["lines"]],[210,180])
        self.assertFalse(r["review_flag"])
    def test_exact_width(self):
        self.assertFalse(report(safe_width_px=210)["lines"][0]["overflow"])
        self.assertEqual(report(safe_width_px=209)["lines"][0]["overflow_px"],1)
    def test_line_limit(self):self.assertTrue(report(max_lines=1)["max_lines_exceeded"])
    def test_no_breaks(self):
        self.assertEqual(report(break_after_word_indices=[])["lines"][0]["estimated_width_px"],402)
    def test_single_word(self):
        r=report(word_widths_px=[40],gap_widths_px=[],break_after_word_indices=[])
        self.assertEqual(r["lines"][0]["estimated_width_px"],40)
    def test_fractional_exactness(self):
        r=parse(b'{"captions":[{"id":"a","word_widths_px":[0.1,0.2],"gap_widths_px":[0],"break_after_word_indices":[],"safe_width_px":0.3,"max_lines":1}]}')
        self.assertFalse(r["captions"][0]["review_flag"])
    def test_abusive_exponent_rejected(self):
        for v in (b"0e999999999",b"1e99999999999999999999999999999",b"0.00000001"):
            raw=b'{"captions":[{"id":"a","word_widths_px":[1,2],"gap_widths_px":['+v+b'],"break_after_word_indices":[],"safe_width_px":10,"max_lines":1}]}'
            with self.assertRaises(ValueError):parse(raw)

    def test_zero_gap(self):
        self.assertEqual(report(gap_widths_px=[0,0,0])["lines"][0]["estimated_width_px"],200)
    def test_bad_breaks(self):
        for value in ([0],[4],[3,2],[2,2],[True]):
            with self.assertRaises(ValueError):report(break_after_word_indices=value)
    def test_bad_widths(self):
        for words in ([0,1,1,1],[-1,1,1,1],[True,1,1,1],[10001,1,1,1],[Decimal("0.00000001"),1,1,1]):
            with self.assertRaises(ValueError):report(word_widths_px=words)
    def test_gap_count(self):
        with self.assertRaises(ValueError):report(gap_widths_px=[10])
    def test_duplicate_and_unknown_fields(self):
        d=doc();d["captions"]*=2
        with self.assertRaises(ValueError):evaluate(d)
        with self.assertRaises(ValueError):report(text="not allowed")
    def test_caps(self):
        with self.assertRaises(ValueError):parse(b" "*(MAX_INPUT+1))
        with self.assertRaises(ValueError):parse(b'{"captions":[],"captions":[]}')
    def test_roundtrip(self):
        self.assertEqual(parse(json.dumps(doc()).encode()),evaluate(doc()))
        self.assertFalse(evaluate(doc())["linguistic_linebreak_verified"])
if __name__=="__main__":unittest.main()
