import json
import unittest
from review import evaluate, parse, MAX_INPUT, MAX_FILE

def value(mark="a", size=10):
    return {"sha256": mark * 64, "size": size}

def row(path="docs/guide.md", mark="a", size=10):
    return {"path": path, **value(mark, size)}

def change(path="docs/guide.md", before=None, after=None):
    return {"path": path, "before": before, "after": after}

def doc(before=None, after=None, expected=None):
    return {"baseline": before or [], "candidate": after or [], "expected_changes": expected or []}

class ReviewTests(unittest.TestCase):
    def test_add_exact(self):
        r = evaluate(doc(after=[row()], expected=[change(after=value())]))
        self.assertTrue(r["exact_manifest_match"])
        self.assertEqual(r["actual_added"], 1)
        self.assertFalse(r["secret_scan_completed"])
        self.assertFalse(r["publication_authorized"])

    def test_remove_exact(self):
        r = evaluate(doc(before=[row()], expected=[change(before=value())]))
        self.assertEqual(r["actual_removed"], 1)
        self.assertTrue(r["exact_manifest_match"])

    def test_modify_exact(self):
        r = evaluate(doc(before=[row()], after=[row(mark="b")],
                         expected=[change(before=value(), after=value("b"))]))
        self.assertEqual(r["actual_modified"], 1)
        self.assertTrue(r["exact_manifest_match"])

    def test_unexpected_changes(self):
        for d in (doc(after=[row()]), doc(before=[row()]),
                  doc(before=[row()], after=[row(size=11)])):
            self.assertEqual(evaluate(d)["changes"][0]["verdict"], "unexpected_change")

    def test_wrong_expected_size(self):
        r = evaluate(doc(after=[row()], expected=[change(after=value(size=11))]))
        self.assertEqual(r["changes"][0]["verdict"], "expected_hash_or_size_mismatch")

    def test_missing_expected(self):
        r = evaluate(doc(expected=[change(after=value())]))
        self.assertEqual(r["changes"][0]["verdict"], "expected_change_not_present")

    def test_noop_declaration_rejected(self):
        with self.assertRaises(ValueError): evaluate(doc(expected=[change(before=value(), after=value())]))

    def test_unchanged_manifest(self):
        r = evaluate(doc(before=[row()], after=[row()]))
        self.assertTrue(r["exact_manifest_match"])
        self.assertEqual(r["changes"], [])

    def test_case_conflict(self):
        with self.assertRaises(ValueError): evaluate(doc(before=[row()], after=[row("docs/Guide.md")]))

    def test_case_directory_conflict(self):
        with self.assertRaises(ValueError): evaluate(doc(after=[row("Docs/a.md"), row("docs/b.md")]))

    def test_duplicate(self):
        with self.assertRaises(ValueError): evaluate(doc(after=[row(), row()]))

    def test_private_and_unsafe_paths(self):
        for p in ("/etc/passwd", "../docs/guide.md", "dir/.env", "config/settings.py",
                  "private/notes.md", "credentials.txt", "backup.zip", "dir/data.json",
                  "x//y.md", "x\\y.md", ".github/README.md", "NUL.txt", "x.py/../y.md"):
            with self.subTest(path=p), self.assertRaises(ValueError): evaluate(doc(after=[row(p)]))

    def test_root_hidden_allowlist(self):
        self.assertEqual(evaluate(doc(after=[row(".gitignore")]))["actual_added"], 1)
        with self.assertRaises(ValueError): evaluate(doc(after=[row("docs/.gitignore")]))

    def test_exact_root_catalog_json(self):
        r = evaluate(doc(after=[row("skills_catalog.json")], expected=[change("skills_catalog.json", after=value())]))
        self.assertTrue(r["exact_manifest_match"])

    def test_json_stays_narrow(self):
        for p in ("docs/skills_catalog.json", "Skills_Catalog.json", "config.json", "other_catalog.json", "skills_catalog.json.bak"):
            with self.subTest(path=p), self.assertRaises(ValueError): evaluate(doc(after=[row(p)]))

    def test_file_directory_collision(self):
        with self.assertRaises(ValueError): evaluate(doc(after=[row("x.py"), row("x.py/y.md")]))

    def test_invalid_hash_size(self):
        for kwargs in ({"mark":"g"}, {"size":True}, {"size":MAX_FILE+1}, {"size":-1}):
            with self.assertRaises(ValueError): evaluate(doc(after=[row(**kwargs)]))

    def test_input_and_list_limits(self):
        with self.assertRaises(ValueError): parse(b" " * (MAX_INPUT+1))
        with self.assertRaises(ValueError): evaluate(doc(after=[row()] * 2001))
        with self.assertRaises(ValueError): parse(b'{"baseline":[],"baseline":[]}')

    def test_json_roundtrip(self):
        self.assertTrue(parse(json.dumps(doc()).encode())["exact_manifest_match"])

if __name__ == "__main__":
    unittest.main()
