#!/usr/bin/env python3
"""Offline synthetic-only tests for original duplicate review helper."""
import contextlib
import hashlib
import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import review as mod


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.original_cwd = Path.cwd()
        self.tmp = tempfile.TemporaryDirectory(prefix="asset-review-")
        os.chdir(self.tmp.name)
        self.root = Path("assets")
        self.root.mkdir()
        (self.root / "same-one.png").write_bytes(b"synthetic-image-bytes")
        (self.root / "same-two.png").write_bytes(b"synthetic-image-bytes")
        (self.root / "changed.mp4").write_bytes(b"synthetic-video-different")

    def tearDown(self):
        os.chdir(self.original_cwd)
        self.tmp.cleanup()

    def test_exact_duplicates_and_no_mutation(self):
        paths = ["same-one.png", "same-two.png", "changed.mp4"]
        before = {p: ((self.root / p).read_bytes(), (self.root / p).stat().st_mtime_ns) for p in paths}
        r = mod.review("assets", paths)
        self.assertEqual(r["files_hashed"], 3)
        self.assertEqual(len(r["exact_duplicate_groups"]), 1)
        self.assertEqual(r["exact_duplicate_groups"][0]["paths"], paths[:2])
        self.assertEqual(r["exact_duplicate_groups"][0]["sha256"], hashlib.sha256(b"synthetic-image-bytes").hexdigest())
        for p in paths:
            self.assertEqual(((self.root / p).read_bytes(), (self.root / p).stat().st_mtime_ns), before[p])

    def test_nested_explicit_file_not_recursive(self):
        sub = self.root / "sub"
        sub.mkdir()
        (sub / "chosen.png").write_bytes(b"chosen")
        (sub / "unselected.png").write_bytes(b"synthetic-image-bytes")
        r = mod.review("assets", ["sub/chosen.png"])
        self.assertEqual(r["files_requested"], 1)
        self.assertEqual(r["entries"][0]["path"], "sub/chosen.png")
        self.assertEqual(r["exact_duplicate_groups"], [])

    def test_missing_file_is_error_other_file_continues(self):
        r = mod.review("assets", ["absent.png", "same-one.png"])
        self.assertEqual(r["files_hashed"], 1)
        self.assertEqual(r["files_with_errors"], 1)

    def test_traversal_absolute_glob_hidden_and_secret_names_refused(self):
        (self.root / ".hidden.png").write_bytes(b"do-not-read")
        (self.root / "credentials.png").write_bytes(b"do-not-read")
        requested = ["../outside.png", "/etc/passwd.png", "*.png", ".hidden.png", "credentials.png",
                     "private/data.png", "same-one.png/../same-two.png", "sub//a.png"]
        with patch.object(mod, "_hash_fd", wraps=mod._hash_fd) as spy:
            r = mod.review("assets", requested)
        self.assertEqual(r["files_with_errors"], len(requested))
        self.assertEqual(spy.call_count, 0)

    def test_non_media_file_refused_before_read(self):
        (self.root / "config.txt").write_bytes(b"do-not-read")
        with patch.object(mod, "_hash_fd", wraps=mod._hash_fd) as spy:
            r = mod.review("assets", ["config.txt"])
        self.assertEqual(r["files_with_errors"], 1)
        self.assertEqual(spy.call_count, 0)

    def test_symlink_final_and_parent_refused(self):
        outside = Path("outside")
        outside.mkdir()
        (outside / "real.png").write_bytes(b"private synthetic")
        (self.root / "linked.png").symlink_to("../outside/real.png")
        (self.root / "dirlink").symlink_to("../outside", target_is_directory=True)
        with patch.object(mod, "_hash_fd", wraps=mod._hash_fd) as spy:
            r = mod.review("assets", ["linked.png", "dirlink/real.png"])
        self.assertEqual(r["files_with_errors"], 2)
        self.assertEqual(spy.call_count, 0)

    def test_symlink_root_refused(self):
        Path("alias").symlink_to("assets", target_is_directory=True)
        with self.assertRaises(OSError):
            mod.review("alias", ["same-one.png"])

    def test_root_outside_project_refused(self):
        with self.assertRaises(mod.Rejected):
            mod.review(str(Path.cwd().parent), ["same-one.png"])

    def test_directory_and_fifo_refused_without_hang(self):
        (self.root / "folder.png").mkdir()
        os.mkfifo(self.root / "pipe.png")
        r = mod.review("assets", ["folder.png", "pipe.png"])
        self.assertEqual(r["files_with_errors"], 2)

    def test_file_size_bound(self):
        with patch.object(mod, "MAX_FILE_BYTES", 3), patch.object(mod, "_hash_fd", wraps=mod._hash_fd) as spy:
            r = mod.review("assets", ["same-one.png"])
        self.assertEqual(r["files_with_errors"], 1)
        self.assertEqual(spy.call_count, 0)

    def test_total_budget_bound(self):
        with patch.object(mod, "MAX_TOTAL_BYTES", len(b"synthetic-image-bytes")):
            r = mod.review("assets", ["same-one.png", "same-two.png"])
        self.assertEqual(r["files_hashed"], 1)
        self.assertEqual(r["files_with_errors"], 1)

    def test_mutation_during_hash_detected(self):
        real_hash = mod._hash_fd
        def mutate(fd, limit):
            result = real_hash(fd, limit)
            with (self.root / "same-one.png").open("ab") as f:
                f.write(b"mutated")
            return result
        with patch.object(mod, "_hash_fd", side_effect=mutate):
            r = mod.review("assets", ["same-one.png"])
        self.assertEqual(r["files_with_errors"], 1)
        self.assertIn("changed", r["entries"][0]["error"])
        self.assertEqual(r["exact_duplicate_groups"], [])

    def test_duplicate_argument_refused(self):
        with self.assertRaises(mod.Rejected):
            mod.review("assets", ["same-one.png", "same-one.png"])

    def test_count_limit(self):
        with patch.object(mod, "MAX_FILES", 1):
            with self.assertRaises(mod.Rejected):
                mod.review("assets", ["same-one.png", "same-two.png"])

    def test_optional_pillow_missing_exact_still_works(self):
        with patch.object(mod, "_pillow", return_value=None):
            r = mod.review("assets", ["same-one.png", "same-two.png"], similarity=True)
        self.assertFalse(r["similarity_available"])
        self.assertEqual(len(r["exact_duplicate_groups"]), 1)

    def test_invalid_image_retains_exact_hash_and_skips_similarity(self):
        if mod._pillow() is None:
            self.skipTest("Pillow not installed")
        r = mod.review("assets", ["same-one.png"], similarity=True)
        self.assertEqual(r["files_hashed"], 1)
        self.assertIn("skipped", r["entries"][0]["similarity_status"])

    def test_perceptual_similarity_distinguishes_nonidentical_near_images(self):
        Image = mod._pillow()
        if Image is None:
            self.skipTest("Pillow not installed")
        img = Image.new("L", (100, 100))
        img.putdata([x for y in range(100) for x in range(100)])
        img.save(self.root / "orig.png")
        # Same gradient and a single minor pixel change cannot be exact bytes.
        img.putpixel((50, 50), 51)
        img.save(self.root / "near.png")
        r = mod.review("assets", ["orig.png", "near.png"], similarity=True)
        self.assertEqual(r["exact_duplicate_groups"], [])
        self.assertEqual(len(r["similar_image_candidates"]), 1)
        self.assertEqual(set(r["similar_image_candidates"][0]["paths"]), {"orig.png", "near.png"})

    def test_image_pixel_budget(self):
        Image = mod._pillow()
        if Image is None:
            self.skipTest("Pillow not installed")
        Image.new("RGB", (10, 10)).save(self.root / "test.png")
        with patch.object(mod, "MAX_IMAGE_PIXELS", 50):
            r = mod.review("assets", ["test.png"], similarity=True)
        self.assertEqual(r["files_hashed"], 1)
        self.assertIn("skipped", r["entries"][0]["similarity_status"])

    def test_empty_file_has_correct_hash(self):
        (self.root / "empty.wav").write_bytes(b"")
        r = mod.review("assets", ["empty.wav"])
        self.assertEqual(r["entries"][0]["sha256"], hashlib.sha256(b"").hexdigest())

    def test_unsupported_platform_fails_closed(self):
        with patch.object(mod, "_platform", side_effect=mod.Rejected("no secure opens")):
            with self.assertRaises(mod.Rejected):
                mod.review("assets", ["same-one.png"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
