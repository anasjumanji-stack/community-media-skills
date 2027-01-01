import json
import unittest
from review import evaluate, parse, MAX_INPUT

def test_row(ident="test-a", kind="positive", status="pass", run_id="run-2", label="evidence-a", links=None):
    return {"id": ident, "requirement_ids": ["req-a"] if links is None else links, "case_kind": kind,
            "status": status, "run_id": run_id, "evidence_label": label}

def doc(tests=None, requirements=None):
    return {"expected_run_id": "run-2",
            "requirements": [{"id": "req-a", "required_cases": ["positive", "negative"]}] if requirements is None else requirements,
            "tests": [test_row(), test_row("test-b", "negative")] if tests is None else tests}

def req(result):
    return result["requirements"][0]

class ReviewTests(unittest.TestCase):
    def test_complete_but_not_verified(self):
        r = evaluate(doc())
        self.assertTrue(r["ledger_review_clear"])
        self.assertFalse(r["actual_tests_executed"])
        self.assertFalse(r["evidence_verified"])
        self.assertFalse(r["quality_certified"])

    def test_missing_traceability(self):
        r = evaluate(doc([]))
        self.assertTrue(req(r)["missing_traceability"])
        self.assertFalse(r["ledger_review_clear"])

    def test_missing_negative_case(self):
        r = evaluate(doc([test_row()]))
        self.assertEqual(req(r)["missing_required_cases"], ["negative"])

    def test_unrun_case(self):
        r = evaluate(doc([test_row(), test_row("test-b", "negative", "not_run", None, None)]))
        self.assertEqual(req(r)["required_cases_without_current_evidenced_pass"], ["negative"])
        self.assertEqual(r["tests"][1]["flags"], ["not_run"])

    def test_stale_evidence(self):
        r = evaluate(doc([test_row(), test_row("test-b", "negative", run_id="run-1")]))
        self.assertEqual(r["tests"][1]["flags"], ["run_id_mismatch"])
        self.assertEqual(req(r)["required_cases_without_current_evidenced_pass"], ["negative"])

    def test_missing_label(self):
        r = evaluate(doc([test_row(label=None), test_row("test-b", "negative")]))
        self.assertIn("missing_evidence_label", r["tests"][0]["flags"])
        self.assertFalse(r["ledger_review_clear"])

    def test_missing_run_id(self):
        r = evaluate(doc([test_row(run_id=None)]))
        self.assertIn("missing_run_id", r["tests"][0]["flags"])

    def test_failure_preserved_even_when_pass_exists(self):
        r = evaluate(doc([test_row(), test_row("test-b", "negative"), test_row("test-c", status="fail")]))
        self.assertEqual(req(r)["required_cases_without_current_evidenced_pass"], [])
        self.assertFalse(r["ledger_review_clear"])
        self.assertEqual(req(r)["linked_flagged_test_ids"], ["test-c"])

    def test_orphan_test(self):
        r = evaluate(doc([test_row(), test_row("test-b", "negative"), test_row("test-c", links=[])]))
        self.assertEqual(r["flagged_test_count"], 1)
        self.assertFalse(r["ledger_review_clear"])

    def test_multi_requirement_link(self):
        requirements = [{"id": "req-a", "required_cases": ["positive"]},
                        {"id": "req-b", "required_cases": ["positive"]}]
        r = evaluate(doc([test_row(links=["req-a", "req-b"])], requirements))
        self.assertEqual(r["declared_complete_requirements"], 2)

    def test_unknown_and_duplicate_links(self):
        for links in (["unknown"], ["req-a", "req-a"]):
            with self.assertRaises(ValueError): evaluate(doc([test_row(links=links)]))

    def test_duplicate_test_and_req_ids(self):
        with self.assertRaises(ValueError): evaluate(doc([test_row(), test_row()]))
        requirement = {"id":"req-a", "required_cases":["positive"]}
        with self.assertRaises(ValueError): evaluate(doc(requirements=[requirement, requirement]))

    def test_unrun_with_evidence_flag(self):
        r = evaluate(doc([test_row(status="not_run")]))
        self.assertIn("unrun_test_has_declared_evidence", r["tests"][0]["flags"])

    def test_invalid_required_cases(self):
        for cases in ([], ["positive","positive"], ["unknown"]):
            with self.assertRaises(ValueError): evaluate(doc(requirements=[{"id":"req-a","required_cases":cases}]))

    def test_no_private_label(self):
        with self.assertRaises(ValueError): evaluate(doc([test_row(label="../logs/file")]))

    def test_input_cap_and_duplicate_key(self):
        with self.assertRaises(ValueError): parse(b" " * (MAX_INPUT + 1))
        with self.assertRaises(ValueError): parse(b'{"tests":[],"tests":[]}')
        with self.assertRaises(ValueError): evaluate(doc([test_row()] * 2001))

    def test_json_roundtrip(self):
        self.assertTrue(parse(json.dumps(doc()).encode())["ledger_review_clear"])

if __name__ == "__main__":
    unittest.main()
