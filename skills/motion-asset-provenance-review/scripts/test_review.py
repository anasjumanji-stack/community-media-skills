import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

import review

D1 = "a" * 64
D2 = "b" * 64

def asset(aid, digest=D1, kind="still", origin="authored", recurring=False):
    return {"id": aid, "sha256": digest, "kind": kind, "origin": origin,
            "recurring_character": recurring}

def video(vid, *refs_by_shot):
    return {"id": vid, "shots": [{"id": f"s-{i}", "asset_ids": refs}
                                 for i, refs in enumerate(refs_by_shot)]}

def manifest(assets, videos):
    return {"version": 1, "assets": assets, "videos": videos}


class ReviewTests(unittest.TestCase):
    def test_same_id_cross_video(self):
        r = review.review(manifest([asset("a")], [video("one", ["a"]), video("two", ["a"])]))
        self.assertEqual(r["cross_video_reuse"][0]["video_ids"], ["one", "two"])
        self.assertEqual(len(r["cross_video_reuse"][0]["usages"]), 2)

    def test_alias_digest_across_video(self):
        r = review.review(manifest([asset("a"), asset("alias")],
                                   [video("one", ["a"]), video("two", ["alias"])]))
        self.assertEqual(r["cross_video_reuse"][0]["asset_ids"], ["a", "alias"])

    def test_same_video_reuse_is_not_cross_video(self):
        r = review.review(manifest([asset("a")], [video("one", ["a"], ["a"])]))
        self.assertEqual(r["cross_video_reuse"], [])
        self.assertEqual(r["counts"]["references"], 2)

    def test_independent_hashes(self):
        r = review.review(manifest([asset("a"), asset("b", D2)],
                                   [video("one", ["a"]), video("two", ["b"])]))
        self.assertFalse(r["cross_video_reuse"])

    def test_recurring_character_model_exemption(self):
        a = asset("m", kind="model3d", recurring=True)
        b = asset("m2", kind="model3d", recurring=True)
        r = review.review(manifest([a, b], [video("one", ["m"]), video("two", ["m2"])]))
        self.assertEqual(r["cross_video_reuse"], [])
        self.assertEqual(len(r["recurring_model_exemptions"]), 1)

    def test_recurring_false_alias_prevents_exemption(self):
        a = asset("m", kind="model3d", recurring=True)
        b = asset("alias", kind="model3d")
        r = review.review(manifest([a, b], [video("one", ["m"]), video("two", ["m"])]))
        self.assertEqual(len(r["cross_video_reuse"]), 1)
        self.assertTrue(r["cross_video_reuse"][0]["conflicting_declarations"])
        self.assertEqual(r["unused_asset_ids"], ["alias"])

    def test_conflicting_origin_blocks_recurring_exemption(self):
        a = asset("m", kind="model3d", recurring=True)
        b = asset("other", kind="model3d", recurring=True, origin="generated")
        r = review.review(manifest([a, b], [video("one", ["m"]), video("two", ["other"])]))
        self.assertEqual(len(r["conflicting_declarations"]), 1)
        self.assertEqual(len(r["cross_video_reuse"]), 1)

    def test_animation_reuse_and_still_alias(self):
        a = asset("anim", kind="animation")
        b = asset("still")
        r = review.review(manifest([a, b], [video("one", ["anim"]), video("two", ["still"])]))
        self.assertEqual(len(r["cross_video_reuse"]), 1)

    def test_animation_cannot_mark_character(self):
        for kind in ("still", "animation"):
            with self.subTest(kind=kind):
                with self.assertRaises(review.Invalid):
                    review.review(manifest([asset("x", kind=kind, recurring=True)],
                                           [video("one", ["x"])]))

    def test_unknown_and_unused_report(self):
        r = review.review(manifest([asset("a", origin="unknown"), asset("b", D2)],
                                   [video("one", ["a"])]))
        self.assertEqual(r["unknown_origin_asset_ids"], ["a"])
        self.assertEqual(r["unused_asset_ids"], ["b"])

    def test_duplicate_ids_and_references(self):
        forms = [
            manifest([asset("a"), asset("a", D2)], [video("one", ["a"])]),
            manifest([asset("a")], [video("one", ["a"]), video("one", ["a"])]),
            manifest([asset("a")], [{"id": "one", "shots": [
                {"id": "s", "asset_ids": ["a"]}, {"id": "s", "asset_ids": ["a"]}]}]),
            manifest([asset("a")], [video("one", ["a", "a"])])]
        for form in forms:
            with self.subTest(form=form), self.assertRaises(review.Invalid):
                review.review(form)

    def test_unknown_asset_reference(self):
        with self.assertRaises(review.Invalid):
            review.review(manifest([asset("a")], [video("one", ["missing"])]))

    def test_malformed_types_and_values(self):
        muts = [
            ("version", True), ("assets", {}), ("videos", []),
        ]
        original = manifest([asset("a")], [video("one", ["a"])])
        for field, value in muts:
            form = copy.deepcopy(original)
            form[field] = value
            with self.subTest(field=field), self.assertRaises(review.Invalid):
                review.review(form)
        for field, value in [("id", "../private"), ("origin", {"url": "x"}),
                             ("kind", []), ("sha256", "A"*64),
                             ("recurring_character", 1), ("source", "path")]:
            form = copy.deepcopy(original)
            form["assets"][0][field] = value
            with self.subTest(field=field), self.assertRaises(review.Invalid):
                review.review(form)

    def test_total_shot_and_ref_bounds(self):
        from unittest.mock import patch
        m = manifest([asset("a")], [video("one", ["a"], ["a"]), video("two", ["a"])])
        with patch.object(review, "MAX_SHOTS", 2):
            with self.assertRaisesRegex(review.Invalid, "total shot limit"):
                review.review(m)
        with patch.object(review, "MAX_REFS", 2):
            with self.assertRaisesRegex(review.Invalid, "total asset reference"):
                review.review(m)

    def run_cli(self, raw, *args):
        result = subprocess.run([sys.executable, str(Path(review.__file__)), *args],
                                input=raw, capture_output=True, check=False)
        return result

    def test_cli_status_and_invalid_sanitization(self):
        def run(raw):
            result = self.run_cli(raw)
            self.assertFalse(result.stderr)
            return result.returncode, json.loads(result.stdout)
        unique = manifest([asset("a")], [video("one", ["a"])])
        duplicate = manifest([asset("a")], [video("one", ["a"]), video("two", ["a"])])
        self.assertEqual(run(json.dumps(unique).encode())[0], 0)
        self.assertEqual(run(json.dumps(duplicate).encode())[0], 1)
        for raw in (b'NaN', b'\xff', b'[' * 1200, b'{"private_test_string":'):
            rc, report = run(raw)
            self.assertEqual(rc, 2)
            self.assertEqual(report["status"], "invalid_manifest")
            self.assertNotIn("private_test_string", json.dumps(report))

    def test_cli_conflict_without_reuse_exit_one(self):
        form = manifest([asset("a"), asset("alias", origin="generated")],
                        [video("one", ["a"])])
        result = self.run_cli(json.dumps(form).encode())
        self.assertEqual(result.returncode, 1)
        report = json.loads(result.stdout)
        self.assertEqual(report["status"], "review_needed")
        self.assertFalse(report["cross_video_reuse"])
        self.assertTrue(report["conflicting_declarations"])

    def test_cli_unknown_origin_exit_one(self):
        form = manifest([asset("a", origin="unknown")], [video("one", ["a"])])
        result = self.run_cli(json.dumps(form).encode())
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)["unknown_origin_asset_ids"], ["a"])

    def test_cli_oversized_stdin(self):
        result = self.run_cli(b" " * (review.MAX_BYTES + 1))
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stdout)["error"], "manifest exceeds byte limit")

    def test_cli_raw_duplicate_nested_key(self):
        raw = b'{"version":1,"assets":[{"id":"a","id":"b"}],"videos":[]}'
        result = self.run_cli(raw)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stdout)["error"], "duplicate JSON object key")

    def test_cli_positional_path_rejected(self):
        result = self.run_cli(b'{}', "forbidden-file.json")
        self.assertEqual(result.returncode, 2)
        self.assertFalse(result.stdout)


if __name__ == "__main__":
    unittest.main()
