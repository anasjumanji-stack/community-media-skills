"""Fictional references only. No external evidence accessed."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "skills/release-evidence-check/scripts/check.py"
spec = importlib.util.spec_from_file_location("release_check", SCRIPT)
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.fake_hash = "a" * 64
        self.dest = {"account_ref": "fake-account", "destination_ref": "fake-dest"}
        self.doc = {"version": 1, "release_id": "demo-01",
                    "asset_ids": ["art-01"], "artifact_sha256": self.fake_hash,
                    "rights": [{"asset_id": "art-01", "basis": "original", "state": "reviewed",
                                "evidence_ref": "rights-01", "reviewed_on": "2030-01-01"}],
                    "qa": {"state": "pass", "artifact_sha256": self.fake_hash,
                           "evidence_ref": "qa-01", "reviewed_on": "2030-01-01"},
                    "destination": self.dest.copy(),
                    "authorization": dict(self.dest, state="approved", artifact_sha256=self.fake_hash,
                                          evidence_ref="approval-01", reviewed_on="2030-01-01"),
                    "publication": {"state": "not_claimed"}}

    def codes(self):
        result = check.check(self.doc)
        return {i["code"] for i in result["issues"] + result["gaps"]}

    def claim(self):
        self.doc["publication"] = dict(self.dest, state="observed_public",
                                      artifact_sha256=self.fake_hash, evidence_ref="public-01",
                                      observed_on="2030-01-01", public_ref="opaque-01")

    def test_valid(self):
        result = check.check(self.doc)
        self.assertTrue(result["consistent"])
        self.assertFalse(result["legal_clearance_verified"])
        self.assertFalse(result["external_publication_verified"])

    def test_missing_asset_rights(self):
        self.doc["asset_ids"].append("art-02")
        self.assertIn("missing_rights_record", self.codes())

    def test_duplicate_rights(self):
        self.doc["rights"].append(self.doc["rights"][0].copy())
        self.assertIn("duplicate_rights_record", self.codes())

    def test_pending_rights(self):
        self.doc["rights"][0]["state"] = "pending"
        self.assertIn("rights_not_reviewed", self.codes())

    def test_missing_review_reference(self):
        del self.doc["rights"][0]["evidence_ref"]
        self.assertIn("rights_evidence_missing", self.codes())

    def test_invalid_date(self):
        self.doc["qa"]["reviewed_on"] = "2030-02-30"
        self.assertIn("qa_date_invalid", self.codes())

    def test_qa_hash_mismatch(self):
        self.doc["qa"]["artifact_sha256"] = "b" * 64
        self.assertIn("qa_artifact_mismatch", self.codes())

    def test_scope_mismatch(self):
        self.doc["authorization"]["account_ref"] = "other"
        self.assertIn("authorization_destination_mismatch", self.codes())

    def test_approval_hash_mismatch(self):
        self.doc["authorization"]["artifact_sha256"] = "b" * 64
        self.assertIn("authorization_artifact_mismatch", self.codes())

    def test_public_claim_without_approval(self):
        self.claim()
        self.doc["authorization"]["state"] = "denied"
        self.assertIn("publication_claim_without_complete_records", self.codes())

    def test_public_claim_wrong_destination(self):
        self.claim()
        self.doc["publication"]["destination_ref"] = "other"
        self.assertIn("publication_destination_mismatch", self.codes())

    def test_valid_claim_is_not_verification(self):
        self.claim()
        result = check.check(self.doc)
        self.assertTrue(result["consistent"])
        self.assertEqual(result["declared_publication_state"], "observed_public")
        self.assertFalse(result["external_publication_verified"])
        self.assertNotIn("opaque-01", json.dumps(result))

    def test_schema_rejects_extra(self):
        self.doc["extra"] = "not_allowed"
        with self.assertRaises(check.InputError):
            check.check(self.doc)

    def test_private_values_excluded(self):
        result = json.dumps(check.check(self.doc))
        self.assertNotIn("fake-account", result)
        self.assertNotIn(self.fake_hash, result)

    def test_manifest_io(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td).resolve() / "release.json"
            path.write_text(json.dumps(self.doc))
            self.assertTrue(check.check(check.read_manifest(path))["consistent"])
            path.write_bytes(b"x" * (check.MAX_BYTES + 1))
            with self.assertRaises(check.InputError):
                check.read_manifest(path)

    def test_symlink(self):
        with tempfile.TemporaryDirectory() as td:
            directory = Path(td).resolve()
            actual = directory / "actual.json"
            actual.write_text(json.dumps(self.doc))
            alias = directory / "alias.json"
            alias.symlink_to(actual)
            with self.assertRaises(OSError):
                check.read_manifest(alias)

    def test_duplicate_json_key(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td).resolve() / "release.json"
            path.write_text('{"version":1,"version":1}')
            with self.assertRaises(check.InputError):
                check.read_manifest(path)

if __name__ == "__main__":
    unittest.main()
