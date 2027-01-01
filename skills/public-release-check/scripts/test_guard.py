"""Offline synthetic tests. Never use real credentials or private files."""
from pathlib import Path
import tempfile
import unittest
from github_public_guard import inspect

class ReleaseGuardTests(unittest.TestCase):
    def test_clean(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "SKILL.md").write_text("Public example and source attribution.", encoding="utf-8")
            self.assertTrue(inspect(root)["ok"])
    def test_synthetic_key(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            marker = "gh" + "p_" + "X" * 30
            (root / "example.txt").write_text(marker, encoding="utf-8")
            self.assertFalse(inspect(root)["ok"])
    def test_binary(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "binary.txt").write_bytes(bytes([65, 0, 66]))
            self.assertFalse(inspect(root)["ok"])
    def test_symlink(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "good.md").write_text("safe", encoding="utf-8")
            (root / "link.md").symlink_to(root / "good.md")
            self.assertFalse(inspect(root)["ok"])
    def test_hidden(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / ".hidden.txt").write_text("hidden", encoding="utf-8")
            self.assertFalse(inspect(root)["ok"])

if __name__ == "__main__":
    unittest.main()
