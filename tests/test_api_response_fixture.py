"""Fictional shape-only fixtures and explicit expectations."""
import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "skills/api-response-fixture-review/scripts/check.py"
spec = importlib.util.spec_from_file_location("fixture_check", SCRIPT)
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)


class FixtureTests(unittest.TestCase):
    def setUp(self):
        self.doc = {"version": 1, "unknown_fields": "reject",
                    "expectations": [{"status": 200, "fields": [
                       {"path": "item.count", "required": True, "types": ["integer"]},
                       {"path": "item.label", "required": False, "types": ["string", "null"]}]}],
                    "fixtures": [{"id": "sample-01", "status": 200, "fields": [
                        {"path": "item.count", "type": "integer"}]}]}
        self.sample = self.doc["fixtures"][0]

    def codes(self):
        return [x["code"] for row in fixture.check(self.doc)["fixtures"] for x in row["issues"]]

    def test_match_optional_absent(self):
        result = fixture.check(self.doc)
        self.assertTrue(result["fixtures_match_contract"])
        self.assertFalse(result["actual_api_verified"])

    def test_required_absent(self):
        self.sample["fields"] = []
        self.assertIn("required_field_missing", self.codes())

    def test_null_allowed(self):
        self.sample["fields"].append({"path": "item.label", "type": "null"})
        self.assertTrue(fixture.check(self.doc)["fixtures_match_contract"])

    def test_null_not_absence(self):
        self.sample["fields"][0]["type"] = "null"
        self.assertIn("field_type_mismatch", self.codes())

    def test_unknown_type(self):
        self.sample["fields"][0]["type"] = "unknown"
        self.assertIn("field_type_unverified", self.codes())

    def test_wrong_status(self):
        self.sample["status"] = 201
        self.assertIn("unexpected_response_status", self.codes())

    def test_uncovered_status(self):
        self.doc["expectations"].append({"status": 404, "fields": []})
        result = fixture.check(self.doc)
        self.assertFalse(result["fixtures_match_contract"])
        self.assertEqual(result["uncovered_expectations"][0]["code"], "status_not_covered")

    def test_unknown_field_reject(self):
        self.sample["fields"].append({"path": "item.extra", "type": "string"})
        self.assertIn("unexpected_field", self.codes())

    def test_unknown_field_allow(self):
        self.doc["unknown_fields"] = "allow"
        self.sample["fields"].append({"path": "item.extra", "type": "string"})
        result = fixture.check(self.doc)
        self.assertTrue(result["fixtures_match_contract"])
        self.assertEqual(result["fixtures"][0]["notices"][0]["code"], "unexpected_field")

    def test_duplicate_expected(self):
        self.doc["expectations"].append(copy.deepcopy(self.doc["expectations"][0]))
        with self.assertRaises(fixture.InputError):
            fixture.check(self.doc)

    def test_duplicate_fixture(self):
        self.doc["fixtures"].append(copy.deepcopy(self.sample))
        with self.assertRaises(fixture.InputError):
            fixture.check(self.doc)

    def test_duplicate_field(self):
        self.sample["fields"].append(copy.deepcopy(self.sample["fields"][0]))
        with self.assertRaises(fixture.InputError):
            fixture.check(self.doc)

    def test_no_raw_values(self):
        self.sample["fields"][0]["value"] = "not_allowed"
        with self.assertRaises(fixture.InputError):
            fixture.check(self.doc)

    def test_no_path_echo(self):
        result = json.dumps(fixture.check(self.doc))
        self.assertNotIn("item.count", result)
        self.assertNotIn("sample-01", result)

    def test_json_duplicate_keys(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td).resolve() / "fixtures.json"
            path.write_text('{"version":1,"version":1}')
            with self.assertRaises(fixture.InputError):
                fixture.read_local(path)

    def test_size_symlink(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td).resolve() / "fixtures.json"
            path.write_text(json.dumps(self.doc))
            self.assertEqual(fixture.read_local(path), self.doc)
            alias = path.parent / "alias.json"
            alias.symlink_to(path)
            with self.assertRaises(OSError):
                fixture.read_local(alias)
            path.write_bytes(b"x" * (fixture.MAX_BYTES + 1))
            with self.assertRaises(fixture.InputError):
                fixture.read_local(path)

if __name__ == "__main__":
    unittest.main()
