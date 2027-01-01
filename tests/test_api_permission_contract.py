"""Fictional design-only scope scenarios, no live API or credential use."""
import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "skills/api-permission-contract-review/scripts/review.py"
spec = importlib.util.spec_from_file_location("permission_review", SCRIPT)
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)


class PermissionTests(unittest.TestCase):
    def setUp(self):
        self.route = {"route": "/v1/widgets/{widget_id}", "method": "GET",
                      "authentication_required": True, "permissions": ["widget.read", "widget.view"]}
        self.doc = {"version": 1, "routes": [self.route],
                    "scenarios": [self.scenario(True, ["widget.read", "widget.view"], "allow"),
                                  self.scenario(False, [], "deny"),
                                  self.scenario(True, ["widget.read"], "deny"),
                                  self.scenario(True, ["widget.view"], "deny")]}

    def scenario(self, authenticated, granted, decision):
        return {"route": self.route["route"], "method": self.route["method"],
                "authenticated": authenticated, "granted": granted, "decision": decision}

    def codes(self):
        result = review.review(self.doc)
        return [r["code"] for r in result["issues"] + result["coverage_gaps"]]

    def test_valid(self):
        result = review.review(self.doc)
        self.assertTrue(result["design_consistent"])
        self.assertFalse(result["actual_enforcement_verified"])
        self.assertFalse(result["security_certified"])

    def test_wrong_decision(self):
        self.doc["scenarios"][2]["decision"] = "allow"
        codes = self.codes()
        self.assertIn("decision_mismatch", codes)
        self.assertIn("missing_single_permission_denial", codes)

    def test_missing_positive(self):
        del self.doc["scenarios"][0]
        self.assertIn("missing_authenticated_allow", self.codes())

    def test_missing_anonymous(self):
        del self.doc["scenarios"][1]
        self.assertIn("missing_anonymous_deny", self.codes())

    def test_missing_one_scope_case(self):
        del self.doc["scenarios"][3]
        self.assertIn("missing_single_permission_denial", self.codes())

    def test_multiple_missing_not_single_coverage(self):
        self.doc["scenarios"][3]["granted"] = []
        self.assertIn("missing_single_permission_denial", self.codes())

    def test_duplicate_scenario(self):
        self.doc["scenarios"].append(copy.deepcopy(self.doc["scenarios"][0]))
        self.assertIn("duplicate_scenario", self.codes())

    def test_unknown_route(self):
        self.doc["scenarios"][0]["route"] = "/v1/other"
        self.assertIn("unknown_route_method", self.codes())

    def test_public_route(self):
        self.route["authentication_required"] = False
        self.route["permissions"] = []
        self.doc["scenarios"] = [self.scenario(False, [], "allow")]
        self.assertTrue(review.review(self.doc)["design_consistent"])

    def test_public_without_anonymous(self):
        self.route["authentication_required"] = False
        self.route["permissions"] = []
        self.doc["scenarios"] = [self.scenario(True, [], "allow")]
        self.assertIn("missing_anonymous_allow", self.codes())

    def test_anonymous_grants_invalid(self):
        self.doc["scenarios"][1]["granted"] = ["widget.view"]
        self.assertIn("anonymous_grants_invalid", self.codes())

    def test_public_route_permissions_invalid(self):
        self.route["authentication_required"] = False
        with self.assertRaises(review.InputError):
            review.review(self.doc)

    def test_no_scope_route_auth_required(self):
        self.route["permissions"] = []
        self.doc["scenarios"] = [self.scenario(True, [], "allow"), self.scenario(False, [], "deny")]
        self.assertTrue(review.review(self.doc)["design_consistent"])

    def test_extra_keys_invalid(self):
        self.doc["scenarios"][0]["extra"] = "not_allowed"
        with self.assertRaises(review.InputError):
            review.review(self.doc)

    def test_invalid_route_url(self):
        self.route["route"] = "https://example.invalid/widget"
        with self.assertRaises(review.InputError):
            review.review(self.doc)

    def test_no_values_echo(self):
        output = json.dumps(review.review(self.doc))
        self.assertNotIn("widget.read", output)
        self.assertNotIn("/v1/widgets", output)

    def test_size_symlink(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td).resolve() / "contract.json"
            path.write_text(json.dumps(self.doc))
            self.assertEqual(review.read_local(path), self.doc)
            link = path.parent / "alias.json"
            link.symlink_to(path)
            with self.assertRaises(OSError):
                review.read_local(link)
            path.write_bytes(b"x" * (review.MAX_BYTES + 1))
            with self.assertRaises(review.InputError):
                review.read_local(path)

    def test_duplicate_json_keys(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td).resolve() / "contract.json"
            path.write_text('{"version":1,"version":1}')
            with self.assertRaises(review.InputError):
                review.read_local(path)

if __name__ == "__main__":
    unittest.main()
