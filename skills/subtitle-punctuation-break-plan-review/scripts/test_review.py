import json
import unittest
from review import evaluate,parse,MAX_INPUT
def doc(**kwargs):
    row={"id":"a","tokens":["t1","t2","t3","t4"],
         "boundaries":[{"after_token_id":"t1","preference":"avoid"},{"after_token_id":"t2","preference":"preferred"},
                       {"after_token_id":"t3","preference":"allowed"}],"selected_break_after":["t2"]}
    row.update(kwargs);return {"captions":[row]}
def result(**kwargs):return evaluate(doc(**kwargs))["captions"][0]
class ReviewTests(unittest.TestCase):
    def test_preferred(self):
        r=evaluate(doc());self.assertEqual(r["flagged_caption_count"],0)
        self.assertFalse(r["linguistic_correctness_verified"])
    def test_allowed_with_unused_preferred(self):
        r=result(selected_break_after=["t3"])
        self.assertFalse(r["review_flag"]);self.assertEqual(r["unselected_preferred_options"],["t2"])
    def test_avoid(self):self.assertEqual(result(selected_break_after=["t1"])["selected_boundary_flags"][0]["flag"],"selected_boundary_avoid")
    def test_missing_label(self):
        d=doc();d["captions"][0]["boundaries"].pop(1)
        r=evaluate(d)["captions"][0]
        self.assertEqual(r["missing_boundary_declarations"],["t2"]);self.assertTrue(r["review_flag"])
    def test_unknown_label(self):
        d=doc();d["captions"][0]["boundaries"][1]["preference"]="unknown"
        self.assertEqual(evaluate(d)["captions"][0]["unknown_boundary_declarations"],["t2"])
    def test_single_token_no_internal(self):
        self.assertFalse(result(tokens=["t1"],boundaries=[],selected_break_after=[])["review_flag"])
    def test_final_not_internal(self):
        with self.assertRaises(ValueError):result(selected_break_after=["t4"])
    def test_order_duplicate_selected(self):
        for value in (["t3","t2"],["t2","t2"],["unknown"]):
            with self.assertRaises(ValueError):result(selected_break_after=value)
    def test_duplicate_token(self):
        with self.assertRaises(ValueError):result(tokens=["t1","t1","t3","t4"])
    def test_invalid_labels_or_duplicate_boundary(self):
        d=doc();d["captions"][0]["boundaries"][0]["preference"]="maybe"
        with self.assertRaises(ValueError):evaluate(d)
        d=doc();d["captions"][0]["boundaries"][0]["after_token_id"]="t2"
        with self.assertRaises(ValueError):evaluate(d)
    def test_no_text_field(self):
        with self.assertRaises(ValueError):result(text="not allowed")
    def test_caps(self):
        with self.assertRaises(ValueError):parse(b" "*(MAX_INPUT+1))
        with self.assertRaises(ValueError):parse(b'{"captions":[],"captions":[]}')
    def test_roundtrip(self):self.assertEqual(parse(json.dumps(doc()).encode()),evaluate(doc()))
if __name__=="__main__":unittest.main()
