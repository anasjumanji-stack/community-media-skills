"""Synthetic numbered intervals, not quotations or account data."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "skills/verse-range-overlap-review/scripts/review.py"
spec = importlib.util.spec_from_file_location("range_review", SCRIPT)
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)


def rec(pair, role, first=10, last=12, chapter=500):
    return {"pair_id": pair, "role": role,
            "range": {"chapter": chapter, "first": first, "last": last}}


def pair(name, first=10, last=12, chapter=500):
    return [rec(name, role, first, last, chapter) for role in ("question", "answer")]


def audit(records):
    return review.analyze({"version": 1, "records": records})


class RangeTests(unittest.TestCase):
    def test_partner_overlap_expected(self):
        result = audit(pair("example-a"))
        self.assertTrue(result["review_clear"])
        self.assertEqual(result["overlaps"]["within_pair_partner"]["count"], 1)

    def test_inclusive_cross_pair(self):
        result = audit(pair("example-a") + pair("example-b", 12, 15))
        self.assertFalse(result["review_clear"])
        overlap = result["overlaps"]["independent_pair"]
        self.assertEqual(overlap["count"], 4)
        self.assertEqual(overlap["examples"][0]["shared_first"], 12)
        self.assertEqual(overlap["examples"][0]["shared_last"], 12)

    def test_disjoint_ranges(self):
        self.assertTrue(audit(pair("example-a") + pair("example-b", 13, 15))["review_clear"])

    def test_other_chapter(self):
        self.assertTrue(audit(pair("example-a") + pair("example-b", chapter=501))["review_clear"])

    def test_disjoint_partner_mismatch_not_duplicate(self):
        result = audit([rec("example-a", "question", 1, 3), rec("example-a", "answer", 10, 12)])
        self.assertFalse(result["review_clear"])
        self.assertEqual(result["partner_range_mismatches"], [{"code": "partner_range_mismatch", "positions": [1, 2]}])
        self.assertEqual(result["overlaps"]["independent_pair"]["count"], 0)

    def test_partial_partner_mismatch(self):
        result = audit([rec("example-a", "question", 1, 3), rec("example-a", "answer", 3, 5)])
        self.assertFalse(result["review_clear"])
        self.assertEqual(len(result["partner_range_mismatches"]), 1)
        self.assertEqual(result["overlaps"]["within_pair_partner"]["count"], 1)

    def test_exact_partner_match(self):
        result = audit(pair("example-a"))
        self.assertEqual(result["partner_range_mismatches"], [])
        self.assertTrue(result["review_clear"])

    def test_partner_chapter_mismatch(self):
        result = audit([rec("example-a", "question", chapter=500), rec("example-a", "answer", chapter=501)])
        self.assertEqual(len(result["partner_range_mismatches"]), 1)
        self.assertEqual(result["overlaps"]["independent_pair"]["count"], 0)

    def test_duplicate_role(self):
        result = audit(pair("example-a") + [rec("example-a", "question")])
        self.assertIn("duplicate_role", [x["code"] for x in result["structural_issues"]])
        self.assertEqual(result["overlaps"]["within_pair_duplicate_role"]["count"], 1)

    def test_missing_partner(self):
        result = audit([rec("example-a", "answer")])
        self.assertIn("missing_role", [x["code"] for x in result["structural_issues"]])

    def test_unresolved(self):
        records = pair("example-a")
        records[1]["range"] = None
        result = audit(records)
        self.assertEqual(result["unresolved_positions"], [2])
        self.assertEqual(result["partner_range_mismatches"], [])
        self.assertEqual(result["structural_issues"], [])
        self.assertFalse(result["review_clear"])

    def test_bad_ranges(self):
        for bad in ({"chapter": 1, "first": True, "last": 2},
                    {"chapter": 1, "first": 3, "last": 2},
                    {"chapter": 1, "first": 0, "last": 2},
                    {"chapter": 1, "first": 1, "last": 100001}):
            records = pair("example-a")
            records[1]["range"] = bad
            self.assertIn("invalid_range", [x["code"] for x in audit(records)["structural_issues"]])

    def test_invalid_role(self):
        records = pair("example-a")
        records[1]["role"] = "extra"
        self.assertIn("invalid_role", [x["code"] for x in audit(records)["structural_issues"]])

    def test_example_limit(self):
        result = audit([r for i in range(20) for r in pair(f"example-{i}")])
        cross = result["overlaps"]["independent_pair"]
        self.assertEqual(cross["count"], 760)
        self.assertEqual(len(cross["examples"]), review.MAX_EXAMPLES)

    def test_no_ids_assertions(self):
        result = audit(pair("opaque-identifier"))
        self.assertNotIn("opaque-identifier", json.dumps(result))
        self.assertFalse(result["actual_recitation_verified"])
        self.assertFalse(result["content_originality_verified"])

    def test_manifest_read_and_size(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td).resolve() / "ledger.json"
            path.write_text(json.dumps({"version": 1, "records": pair("sample")}))
            self.assertTrue(review.analyze(review.read_local(path))["review_clear"])
            path.write_bytes(b"x" * (review.MAX_BYTES + 1))
            with self.assertRaises(review.InputError):
                review.read_local(path)

    def test_symlink_and_parent(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td).resolve()
            path = base / "ledger.json"
            path.write_text("{}")
            alias = base / "alias.json"
            alias.symlink_to(path)
            with self.assertRaises(OSError):
                review.read_local(alias)
            with self.assertRaises(review.InputError):
                review.read_local(base / ".." / path.name)

    def test_duplicate_json_key(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td).resolve() / "ledger.json"
            path.write_text('{"version":1,"version":1}')
            with self.assertRaises(review.InputError):
                review.read_local(path)

if __name__ == "__main__":
    unittest.main()
