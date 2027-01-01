"""Fictional sanitized endpoint shapes, no live requests."""
import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "skills/api-shape-regression-review/scripts/compare.py"
spec = importlib.util.spec_from_file_location("shape_compare", SCRIPT)
shape = importlib.util.module_from_spec(spec)
spec.loader.exec_module(shape)


class ShapeTests(unittest.TestCase):
    def setUp(self):
        self.before = {"version": 1, "endpoints": [
            {"route": "/v1/widgets/{widget_id}", "method": "GET", "responses": [
                {"status": 200, "fields": [
                    {"path": "widget.count", "types": ["integer"], "observed_missing": False},
                    {"path": "widget.label", "types": ["string", "null"], "observed_missing": None}]}]}]}
        self.after = copy.deepcopy(self.before)
        self.response = self.after["endpoints"][0]["responses"][0]
        self.field = self.response["fields"][0]

    def findings(self):
        return shape.compare(self.before, self.after)["finding_counts"]

    def test_same(self):
        result = shape.compare(self.before, self.after)
        self.assertTrue(result["no_reported_differences"])
        self.assertFalse(result["live_api_verified"])
        self.assertFalse(result["breaking_change_verified"])

    def test_route_add_remove(self):
        self.after["endpoints"][0]["route"] = "/v2/widgets/{widget_id}"
        self.assertEqual(self.findings(), {"endpoint_added": 1, "endpoint_removed": 1})

    def test_method_change(self):
        self.after["endpoints"][0]["method"] = "POST"
        self.assertEqual(self.findings(), {"endpoint_added": 1, "endpoint_removed": 1})

    def test_status_add_remove(self):
        self.response["status"] = 201
        self.assertEqual(self.findings(), {"status_added": 1, "status_removed": 1})

    def test_field_add_remove(self):
        self.field["path"] = "widget.total"
        self.assertEqual(self.findings(), {"field_added": 1, "field_removed": 1})

    def test_type_change(self):
        self.field["types"] = ["number", "null"]
        self.assertEqual(self.findings(), {"field_types_added": 1, "field_types_removed": 1})

    def test_new_missingness(self):
        self.field["observed_missing"] = True
        self.assertEqual(self.findings(), {"new_observed_missingness": 1})

    def test_unknown_not_new_missingness(self):
        self.response["fields"][1]["observed_missing"] = True
        self.assertEqual(self.findings(), {"missingness_measurement_changed": 1})

    def test_type_order_not_difference(self):
        self.response["fields"][1]["types"].reverse()
        self.assertEqual(self.findings(), {})

    def test_invalid_route(self):
        for route in ("https://example.invalid/item", "/v1/items?query=x", "/../item"):
            self.after["endpoints"][0]["route"] = route
            with self.assertRaises(shape.InputError):
                self.findings()

    def test_duplicate_field(self):
        self.response["fields"].append(copy.deepcopy(self.field))
        with self.assertRaises(shape.InputError):
            self.findings()

    def test_duplicate_status(self):
        self.after["endpoints"][0]["responses"].append(copy.deepcopy(self.response))
        with self.assertRaises(shape.InputError):
            self.findings()

    def test_duplicate_endpoint(self):
        self.after["endpoints"].append(copy.deepcopy(self.after["endpoints"][0]))
        with self.assertRaises(shape.InputError):
            self.findings()

    def test_invalid_missingness(self):
        self.field["observed_missing"] = 0
        with self.assertRaises(shape.InputError):
            self.findings()

    def test_extra_data_rejected(self):
        self.field["value"] = "not_allowed"
        with self.assertRaises(shape.InputError):
            self.findings()

    def test_privacy(self):
        self.field["types"] = ["number"]
        serialized = json.dumps(shape.compare(self.before, self.after))
        self.assertNotIn("widget.count", serialized)
        self.assertNotIn("/v1/widgets", serialized)

    def test_size_and_symlink(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td).resolve() / "inventory.json"
            path.write_text(json.dumps(self.before))
            self.assertEqual(shape.load(path), self.before)
            alias = path.parent / "alias.json"
            alias.symlink_to(path)
            with self.assertRaises(OSError):
                shape.load(alias)
            path.write_bytes(b"x" * (shape.MAX_BYTES + 1))
            with self.assertRaises(shape.InputError):
                shape.load(path)

    def test_duplicate_json_key(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td).resolve() / "inventory.json"
            path.write_text('{"version":1,"version":1}')
            with self.assertRaises(shape.InputError):
                shape.load(path)

if __name__ == "__main__":
    unittest.main()
