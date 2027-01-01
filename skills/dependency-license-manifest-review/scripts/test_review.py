import json
import unittest
from review import evaluate, parse, MAX_INPUT

def row(**kwargs):
    item = {"name": "example-library", "version": "1.0", "artifact": "source",
            "declared_spdx": "MIT", "source_url": "https://example.org/project",
            "evidence_date": "2027-01-15", "commercial_use": "yes",
            "license_documentation": "available", "attribution": "not-required"}
    item.update(kwargs)
    return item

def doc(rows=None):
    return {"as_of_date": "2027-02-01", "max_evidence_age_days": 180,
            "dependencies": [row()] if rows is None else rows}

def flags(**kwargs):
    return evaluate(doc([row(**kwargs)]))["records"][0]["review_flags"]

class ReviewTests(unittest.TestCase):
    def test_declared_not_verified(self):
        r = evaluate(doc())
        self.assertEqual(r["flagged_count"], 0)
        self.assertFalse(r["legal_clearance"])
        self.assertFalse(r["commercial_permissions_verified"])
        self.assertFalse(r["source_links_verified"])

    def test_spdx_no_legal_inference(self):
        self.assertEqual(flags(declared_spdx="GPL-3.0-only"), [])
        self.assertEqual(flags(declared_spdx="MIT", commercial_use="no"), ["commercial_use_declared_restricted"])

    def test_license_expression_retained(self):
        r = evaluate(doc([row(declared_spdx="(MIT OR Apache-2.0)")]))
        self.assertEqual(r["records"][0]["declared_spdx"], "(MIT OR Apache-2.0)")

    def test_unknown_license(self):
        for value in (None, "NOASSERTION", "NONE", "UNKNOWN"):
            self.assertIn("license_declaration_missing_or_unknown", flags(declared_spdx=value))

    def test_missing_evidence(self):
        self.assertEqual(flags(source_url=None, evidence_date=None), ["source_link_missing", "evidence_date_missing"])

    def test_stale_evidence(self):
        self.assertEqual(flags(evidence_date="2025-01-01"), ["evidence_stale"])

    def test_future_date(self):
        with self.assertRaises(ValueError): evaluate(doc([row(evidence_date="2027-02-02")]))

    def test_unknown_commercial_and_docs(self):
        self.assertEqual(flags(commercial_use="unknown", license_documentation="missing"),
                         ["commercial_use_unknown", "license_documentation_missing"])

    def test_attribution(self):
        for value, expected in (("required", "attribution_obligation_review"),
                                ("unknown", "attribution_unknown"), ("missing", "attribution_missing")):
            self.assertEqual(flags(attribution=value), [expected])

    def test_unsafe_links(self):
        for link in ("http://example.org", "https://demo-user:demo-value" + chr(64) + "example.org", "https://example.org?token=secret",
                     "https://example.org#secret", "https://127.0.0.1", "https://localhost",
                     "https://server.local", "https://example.org/../private",
                     "https://example.org/path%2Ftoken"):
            with self.subTest(link=link), self.assertRaises(ValueError):
                evaluate(doc([row(source_url=link)]))

    def test_duplicate_version_artifact(self):
        with self.assertRaises(ValueError): evaluate(doc([row(), row()]))

    def test_distinct_artifact(self):
        self.assertEqual(evaluate(doc([row(), row(artifact="weights")]))["dependency_count"], 2)

    def test_extra_fields_and_invalid_enum(self):
        with self.assertRaises(ValueError): evaluate(doc([row(secret="no")]))
        with self.assertRaises(ValueError): evaluate(doc([row(commercial_use=True)]))

    def test_malformed_dates(self):
        with self.assertRaises(ValueError): evaluate(doc([row(evidence_date="2027-02-30")]))

    def test_input_cap_and_duplicate_keys(self):
        with self.assertRaises(ValueError): parse(b" " * (MAX_INPUT + 1))
        with self.assertRaises(ValueError): parse(b'{"as_of_date":"2027-02-01","as_of_date":"2027-02-02"}')
        with self.assertRaises(ValueError): evaluate(doc([row()] * 1001))

    def test_roundtrip(self):
        self.assertEqual(parse(json.dumps(doc()).encode())["dependency_count"], 1)

if __name__ == "__main__":
    unittest.main()
