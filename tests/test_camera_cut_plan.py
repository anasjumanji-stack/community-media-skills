"""Synthetic geometry, no renderer or real scene assets."""
import copy
import importlib.util
import json
import math
from pathlib import Path
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "skills/camera-cut-plan-builder/scripts/build.py"
spec = importlib.util.spec_from_file_location("camera_build", SCRIPT)
camera = importlib.util.module_from_spec(spec)
spec.loader.exec_module(camera)


class CameraTests(unittest.TestCase):
    def setUp(self):
        self.doc = {"version": 1, "aspect_ratio": 0.5625, "vertical_fov_deg": 45,
                    "inclination_deg": 15,
                    "safe_frame": {"left": .1, "right": .9, "bottom": .12, "top": .86},
                    "shots": [{"shot_type": "wide", "subject": [0,0,1],
                               "half_extents": [1,.5,.6], "azimuth_deg": 35}]}
        self.shot = self.doc["shots"][0]

    def test_determinism(self):
        self.assertEqual(camera.build(self.doc), camera.build(self.doc))

    def test_safe_bounds(self):
        for angle in (0, 35, 90, 180, 270):
            self.shot["azimuth_deg"] = angle
            for incl in (-75, 0, 30, 75):
                self.doc["inclination_deg"] = incl
                result = camera.build(self.doc)["draft_shots"][0]["projected_box"]
                self.assertGreaterEqual(result["left"], .1)
                self.assertLessEqual(result["right"], .9)
                self.assertGreaterEqual(result["bottom"], .12)
                self.assertLessEqual(result["top"], .86)

    def test_wide_farther_than_medium_detail(self):
        distances = []
        for kind in ("wide", "medium", "detail"):
            self.shot["shot_type"] = kind
            distances.append(camera.build(self.doc)["draft_shots"][0]["distance"])
        self.assertGreater(distances[0], distances[1])
        self.assertGreater(distances[1], distances[2])

    def test_distance_matches_camera_position(self):
        row = camera.build(self.doc)["draft_shots"][0]
        self.assertAlmostEqual(math.dist(row["camera_position"], row["look_at"]), row["distance"])

    def test_up_orthogonal(self):
        row = camera.build(self.doc)["draft_shots"][0]
        direction = [x-y for x,y in zip(row["camera_position"], row["look_at"])]
        self.assertAlmostEqual(camera.dot(direction, row["up"]), 0)
        self.assertAlmostEqual(camera.dot(row["up"], row["up"]), 1)

    def test_tighter_safe_frame_increases_distance(self):
        first = camera.build(self.doc)["draft_shots"][0]["distance"]
        self.doc["safe_frame"]["left"] = .4
        self.assertGreater(camera.build(self.doc)["draft_shots"][0]["distance"], first)

    def test_invalid_fov(self):
        self.doc["vertical_fov_deg"] = 0
        with self.assertRaises(camera.InputError):
            camera.build(self.doc)

    def test_invalid_extent(self):
        self.shot["half_extents"] = [0, 1, 1]
        with self.assertRaises(camera.InputError):
            camera.build(self.doc)

    def test_infinite_coordinate(self):
        self.shot["subject"] = [float("inf"), 0, 0]
        with self.assertRaises(camera.InputError):
            camera.build(self.doc)

    def test_invalid_safe_frame(self):
        self.doc["safe_frame"]["left"] = .6
        with self.assertRaises(camera.InputError):
            camera.build(self.doc)

    def test_unknown_shot(self):
        self.shot["shot_type"] = "other"
        with self.assertRaises(camera.InputError):
            camera.build(self.doc)

    def test_no_render_claim(self):
        result = camera.build(self.doc)
        self.assertFalse(result["rendered_framing_verified"])
        self.assertFalse(result["collision_check_performed"])

    def test_aspect_fit(self):
        self.doc["aspect_ratio"] = 2.0
        wide = camera.build(self.doc)["draft_shots"][0]["distance"]
        self.doc["aspect_ratio"] = 0.25
        narrow = camera.build(self.doc)["draft_shots"][0]["distance"]
        self.assertGreater(narrow, wide)

    def test_json_size_and_symlink(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td).resolve() / "shots.json"
            path.write_text(json.dumps(self.doc))
            self.assertEqual(camera.read_local(path), self.doc)
            link = path.parent / "alias.json"
            link.symlink_to(path)
            with self.assertRaises(OSError):
                camera.read_local(link)
            path.write_bytes(b"x" * (camera.MAX_BYTES + 1))
            with self.assertRaises(camera.InputError):
                camera.read_local(path)

    def test_duplicate_keys(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td).resolve() / "shots.json"
            path.write_text('{"version":1,"version":1}')
            with self.assertRaises(camera.InputError):
                camera.read_local(path)

if __name__ == "__main__":
    unittest.main()
