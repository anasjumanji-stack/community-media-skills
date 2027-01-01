import json
import unittest
from build import evaluate, parse, MAX_INPUT

def doc():
    return {"source": {"width": 1920, "height": 1080, "fps_num": 24000, "fps_den": 1001,
                       "duration_ms": 20000},
            "target": {"width": 720, "height": 1280, "fps_num": 30, "fps_den": 1,
                       "video_codec": "h264", "audio_codec": "aac", "container": "mp4",
                       "video_kbps": 3500, "audio_kbps": 128, "audio_sample_rate": 48000},
            "geometry": "fit", "approved_crop": False}

class BuildTests(unittest.TestCase):
    def test_letterbox(self):
        r = evaluate(doc())
        g = r["geometry"]
        self.assertEqual((g["content_width"], g["content_height"]), (720, 404))
        self.assertEqual(g["padding"], {"left":0,"right":0,"top":438,"bottom":438})
        self.assertFalse(r["encoder_executed"])
        self.assertFalse(r["platform_acceptance_verified"])

    def test_pillarbox(self):
        d = doc()
        d["source"].update(width=720, height=1280)
        d["target"].update(width=1920, height=1080)
        r = evaluate(d)["geometry"]
        self.assertEqual(r["content_height"], 1080)
        self.assertEqual(r["content_width"], 606)
        self.assertEqual(r["padding"]["left"] + r["padding"]["right"], 1314)

    def test_same_aspect(self):
        d = doc()
        d["target"].update(width=960, height=540)
        r = evaluate(d)
        self.assertEqual(sum(r["geometry"]["padding"].values()), 0)
        self.assertEqual(r["aspect_relative_rounding_error"], 0)

    def test_crop_approval_required(self):
        d = doc()
        d["geometry"] = "crop"
        with self.assertRaises(ValueError): evaluate(d)

    def test_approved_crop(self):
        d = doc()
        d.update(geometry="crop", approved_crop=True)
        r = evaluate(d)
        crop = r["geometry"]["source_crop"]
        self.assertEqual((crop["width"], crop["height"]), (594, 1056))
        self.assertAlmostEqual(crop["width"] / crop["height"], 9 / 16)
        self.assertGreater(r["geometry"]["source_area_removed_fraction"], .6)
        self.assertIn("verify_center_crop_visually", r["warnings"])

    def test_exact_crop_impossible(self):
        d = doc()
        d["source"].update(width=10, height=10)
        d.update(geometry="crop", approved_crop=True)
        with self.assertRaises(ValueError): evaluate(d)

    def test_upscale_detected(self):
        d = doc()
        d["source"].update(width=320,height=180)
        self.assertIn("upscaling_requested", evaluate(d)["warnings"])

    def test_frame_rate_warning(self):
        self.assertIn("target_fps_exceeds_source_no_new_motion_guarantee", evaluate(doc())["warnings"])
        d = doc()
        d["target"].update(fps_num=15)
        self.assertIn("target_fps_below_source_review_motion", evaluate(d)["warnings"])

    def test_nominal_size(self):
        self.assertEqual(evaluate(doc())["nominal_payload_bytes"], 9_070_000)

    def test_target_even_dimensions(self):
        d = doc()
        d["target"]["width"] = 721
        with self.assertRaises(ValueError): evaluate(d)

    def test_bad_codec(self):
        d = doc()
        d["target"]["video_codec"] = "anything"
        with self.assertRaises(ValueError): evaluate(d)

    def test_invalid_rate_and_audio(self):
        for key, value in (("fps_den", 0), ("fps_num", 241), ("audio_sample_rate", True),
                           ("audio_sample_rate", 22050), ("video_kbps", -1)):
            d = doc()
            d["target"][key] = value
            with self.assertRaises(ValueError): evaluate(d)

    def test_invalid_duration(self):
        d = doc()
        d["source"]["duration_ms"] = 0
        with self.assertRaises(ValueError): evaluate(d)

    def test_extreme_aspect_fit_rejected(self):
        d = doc()
        d["source"].update(width=16384,height=2)
        with self.assertRaises(ValueError): evaluate(d)

    def test_bounds_and_schema(self):
        with self.assertRaises(ValueError): parse(b" " * (MAX_INPUT + 1))
        with self.assertRaises(ValueError): parse(b'{"source":{},"source":{}}')
        d = doc()
        d["target"]["extra"] = 5
        with self.assertRaises(ValueError): evaluate(d)

    def test_roundtrip(self):
        self.assertEqual(evaluate(doc()), parse(json.dumps(doc()).encode()))

if __name__ == "__main__":
    unittest.main()
