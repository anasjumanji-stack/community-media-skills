"""Synthetic fixture tests; no real media or services."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "skills/render-queue-verifier/scripts/verify.py"
spec = importlib.util.spec_from_file_location("queue_verify", SCRIPT)
queue = importlib.util.module_from_spec(spec)
spec.loader.exec_module(queue)


class QueueTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.fd = queue.open_root(self.root)
        self.addCleanup(os.close, self.fd)

    def complete(self, uid="shot-01", name="one.mp4", data=b"synthetic"):
        (self.root / name).write_bytes(data)
        return {"id": uid, "output": name, "state": "completed",
                "sha256": hashlib.sha256(data).hexdigest()}

    def pending(self, uid="shot-02", name="two.mp4"):
        return {"id": uid, "output": name, "state": "pending"}

    def test_complete_and_resume(self):
        result = queue.verify(self.fd, [self.complete(), self.pending()])
        self.assertTrue(result["queue_consistent"])
        self.assertEqual(result["verified_completed"], 1)
        self.assertEqual(result["jobs"][1]["resume"], "candidate")

    def test_duplicate_id(self):
        result = queue.verify(self.fd, [self.complete(), self.pending("shot-01")])
        self.assertFalse(result["queue_consistent"])
        self.assertIn("duplicate_id", result["jobs"][0]["issues"])
        self.assertEqual(result["jobs"][1]["resume"], "hold")

    def test_duplicate_path(self):
        one = self.complete()
        two = dict(one, id="shot-02")
        result = queue.verify(self.fd, [one, two])
        self.assertIn("duplicate_output", result["jobs"][1]["issues"])

    def test_duplicate_content(self):
        result = queue.verify(self.fd, [self.complete(), self.complete("shot-02", "two.mp4")])
        self.assertIn("duplicate_content", result["jobs"][1]["issues"])
        self.assertEqual(result["verified_completed"], 0)

    def test_hash_mismatch(self):
        job = self.complete()
        (self.root / job["output"]).write_bytes(b"changed")
        self.assertIn("hash_mismatch", queue.verify(self.fd, [job])["jobs"][0]["issues"])

    def test_missing_completed(self):
        job = self.complete()
        (self.root / job["output"]).unlink()
        self.assertIn("missing_completed_output", queue.verify(self.fd, [job])["jobs"][0]["issues"])

    def test_metadata_mismatch(self):
        job = dict(self.complete(), expected={"width": 720, "fps": 24},
                   reported={"width": 720, "fps": 30})
        self.assertIn("reported_metadata_mismatch", queue.verify(self.fd, [job])["jobs"][0]["issues"])

    def test_claim_not_public_proof(self):
        job = dict(self.complete(), publication={"state": "claimed", "reference": "opaque-01"})
        result = queue.verify(self.fd, [job])
        self.assertTrue(result["queue_consistent"])
        self.assertFalse(result["jobs"][0]["remote_publication_verified"])
        self.assertNotIn("opaque-01", json.dumps(result))

    def test_duplicate_claim(self):
        publication = {"state": "claimed", "reference": "opaque-01"}
        one = dict(self.complete(), publication=publication)
        two = dict(self.complete("shot-02", "two.mp4", b"distinct"), publication=publication)
        self.assertIn("duplicate_publication_reference", queue.verify(self.fd, [one, two])["jobs"][1]["issues"])

    def test_pending_claim(self):
        job = dict(self.pending(), publication={"state": "claimed", "reference": "opaque-01"})
        self.assertIn("unverified_publication_claim", queue.verify(self.fd, [job])["jobs"][0]["issues"])

    def test_existing_pending(self):
        (self.root / "two.mp4").write_bytes(b"partial")
        self.assertIn("existing_unverified_output", queue.verify(self.fd, [self.pending()])["jobs"][0]["issues"])

    def test_parent_traversal(self):
        self.assertIn("invalid_relative_path", queue.verify(self.fd, [self.pending(name="../one.mp4")])["jobs"][0]["issues"])

    def test_symlink_output(self):
        job = self.complete()
        (self.root / "link.mp4").symlink_to(self.root / job["output"])
        self.assertIn("unsafe_or_unreadable_output", queue.verify(self.fd, [self.pending(name="link.mp4")])["jobs"][0]["issues"])

    def test_symlink_parent(self):
        (self.root / "real").mkdir()
        (self.root / "link").symlink_to(self.root / "real")
        self.assertIn("unsafe_or_unreadable_output", queue.verify(self.fd, [self.pending(name="link/new.mp4")])["jobs"][0]["issues"])

    def test_hardlink(self):
        job = self.complete()
        os.link(self.root / job["output"], self.root / "other.mp4")
        self.assertIn("unsafe_or_unreadable_output", queue.verify(self.fd, [job])["jobs"][0]["issues"])

    def test_duplicate_json_key(self):
        (self.root / "queue.json").write_text('{"version":1,"version":1,"jobs":[]}')
        with self.assertRaises(queue.QueueError):
            queue.read_manifest(self.fd, "queue.json")

    def test_manifest_and_privacy(self):
        job = self.complete(name="hidden-name.mp4")
        (self.root / "queue.json").write_text(json.dumps({"version": 1, "jobs": [job]}))
        report = queue.verify(self.fd, queue.read_manifest(self.fd, "queue.json"))
        self.assertNotIn("hidden-name.mp4", json.dumps(report))
        self.assertNotIn(job["sha256"], json.dumps(report))

if __name__ == "__main__":
    unittest.main()
