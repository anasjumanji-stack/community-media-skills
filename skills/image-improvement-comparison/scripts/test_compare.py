#!/usr/bin/env python3
"""Offline synthetic tests only; no external models, real user assets or network."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import compare as mod

Image = mod.pillow_modules()


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        self.cwd = Path.cwd()
        self.tmp = tempfile.TemporaryDirectory(prefix="image-compare-")
        os.chdir(self.tmp.name)
        Path("assets").mkdir()
        self.root = Path("assets")

    def tearDown(self):
        os.chdir(self.cwd)
        self.tmp.cleanup()

    @unittest.skipIf(Image is None, "Pillow not installed")
    def test_exact_equivalent_pixels_dimensions(self):
        img = Image.new("RGB", (32, 24), (45, 90, 120))
        img.save(self.root / "before.png")
        img.save(self.root / "after.png")
        before = (self.root / "before.png").read_bytes()
        result = mod.compare("assets", "before.png", "after.png")
        self.assertEqual(result["status"], "review")
        self.assertEqual(result["actual_dimension_change"], {"width": 0, "height": 0})
        self.assertEqual(result["aligned_downsample"]["mean_absolute_rgb_difference"], 0)
        self.assertTrue(result["aligned_downsample"]["identical_at_comparison_resolution"])
        self.assertIsNone(result["aligned_downsample"]["psnr_db"])
        self.assertEqual((self.root / "before.png").read_bytes(), before)

    @unittest.skipIf(Image is None, "Pillow not installed")
    def test_larger_same_aspect_dimensions_and_neutral_fidelity(self):
        Image.new("RGB", (16, 12), (70, 80, 90)).save(self.root / "before.png")
        Image.new("RGB", (32, 24), (70, 80, 90)).save(self.root / "after.png")
        r = mod.compare("assets", "before.png", "after.png")
        self.assertEqual(r["actual_dimension_change"], {"width": 16, "height": 12})
        self.assertTrue(r["aligned_downsample"]["candidate_downsampled_to_baseline"])
        self.assertEqual(r["aligned_downsample"]["mean_absolute_rgb_difference"], 0)
        self.assertIn("Manual visual review", r["verdict"])

    @unittest.skipIf(Image is None, "Pillow not installed")
    def test_color_change_and_signed_shift(self):
        Image.new("RGB", (12, 8), (10, 20, 30)).save(self.root / "before.png")
        Image.new("RGB", (24, 16), (20, 15, 30)).save(self.root / "after.png")
        r = mod.compare("assets", "before.png", "after.png")
        c = r["aligned_downsample"]
        self.assertEqual(c["mean_absolute_rgb_difference"], 5.0)
        self.assertEqual(c["mean_rgb_shift_after_minus_before"], [10.0, -5.0, 0.0])
        self.assertFalse(c["identical_at_comparison_resolution"])

    @unittest.skipIf(Image is None, "Pillow not installed")
    def test_aspect_mismatch_not_stretched(self):
        Image.new("RGB", (16, 12)).save(self.root / "before.png")
        Image.new("RGB", (24, 24)).save(self.root / "after.png")
        self.assertEqual(mod.compare("assets", "before.png", "after.png")["aligned_downsample"]["status"], "not_comparable")

    @unittest.skipIf(Image is None, "Pillow not installed")
    def test_smaller_candidate_not_upsampled(self):
        Image.new("RGB", (32, 24)).save(self.root / "before.png")
        Image.new("RGB", (16, 12)).save(self.root / "after.png")
        r = mod.compare("assets", "before.png", "after.png")
        self.assertEqual(r["aligned_downsample"]["status"], "not_comparable")
        self.assertIn("smaller", r["aligned_downsample"]["reason"])

    @unittest.skipIf(Image is None, "Pillow not installed")
    def test_alpha_changes_disable_aligned_comparison(self):
        Image.new("RGBA", (16, 12), (0, 0, 0, 100)).save(self.root / "before.png")
        Image.new("RGB", (16, 12), (0, 0, 0)).save(self.root / "after.png")
        r = mod.compare("assets", "before.png", "after.png")
        self.assertTrue(r["before"]["transparency_present"])
        self.assertEqual(r["aligned_downsample"]["status"], "not_comparable")

    @unittest.skipIf(Image is None, "Pillow not installed")
    def test_different_embedded_profiles_disable_comparison(self):
        Image.new("RGB", (16, 12)).save(self.root / "before.png", icc_profile=b"synthetic-profile-a")
        Image.new("RGB", (16, 12)).save(self.root / "after.png", icc_profile=b"synthetic-profile-b")
        report = mod.compare("assets", "before.png", "after.png")
        self.assertEqual(report["aligned_downsample"]["status"], "not_comparable")
        self.assertIn("ICC", report["aligned_downsample"]["reason"])

    @unittest.skipIf(Image is None, "Pillow not installed")
    def test_edge_proxy_and_flat_residual(self):
        plain = Image.new("L", (48, 48), 100)
        striped = Image.new("L", (48, 48))
        striped.putdata([80 if x % 4 < 2 else 140 for y in range(48) for x in range(48)])
        self.assertEqual(mod.proxies(plain, Image)["edge_gradient_mean"], 0)
        self.assertEqual(mod.proxies(plain, Image)["flat_residual_mean"], 0)
        self.assertGreater(mod.proxies(striped, Image)["edge_gradient_mean"], 0)

    @unittest.skipIf(Image is None, "Pillow not installed")
    def test_comparison_resolution_bounded(self):
        Image.new("RGB", (640, 480), (30, 40, 50)).save(self.root / "before.png")
        Image.new("RGB", (1280, 960), (30, 40, 50)).save(self.root / "after.png")
        r = mod.compare("assets", "before.png", "after.png")
        self.assertLessEqual(max(r["aligned_downsample"]["bounded_comparison_size"]), mod.MAX_ANALYSIS_EDGE)
        self.assertEqual(r["aligned_downsample"]["baseline_size"], [640, 480])

    @unittest.skipIf(Image is None, "Pillow not installed")
    def test_pixel_cap_and_byte_cap(self):
        Image.new("RGB", (16, 16)).save(self.root / "before.png")
        Image.new("RGB", (16, 16)).save(self.root / "after.png")
        with patch.object(mod, "MAX_PIXELS", 100):
            with self.assertRaises(mod.Rejected):
                mod.compare("assets", "before.png", "after.png")
        with patch.object(mod, "MAX_BYTES", 5):
            with self.assertRaises(mod.Rejected):
                mod.compare("assets", "before.png", "after.png")

    @unittest.skipIf(Image is None, "Pillow not installed")
    def test_exif_orientation_rejected(self):
        exif = Image.Exif()
        exif[274] = 6
        Image.new("RGB", (16, 12)).save(self.root / "before.jpg", exif=exif)
        Image.new("RGB", (16, 12)).save(self.root / "after.png")
        with self.assertRaisesRegex(mod.Rejected, "orientation"):
            mod.compare("assets", "before.jpg", "after.png")

    @unittest.skipIf(Image is None, "Pillow not installed")
    def test_multiframe_refused(self):
        Image.new("RGB", (16, 12)).save(self.root / "before.tiff", save_all=True,
                                            append_images=[Image.new("RGB", (16, 12), "red")])
        Image.new("RGB", (16, 12)).save(self.root / "after.png")
        with self.assertRaisesRegex(mod.Rejected, "multi-frame"):
            mod.compare("assets", "before.tiff", "after.png")

    def test_invalid_paths_fail_before_open(self):
        for bad in ["../outside.png", "/etc/passwd.png", "*.png", ".hidden.png",
                    "private/photo.png", "credentials.png", "a//b.png", "code.py"]:
            with self.subTest(bad=bad):
                with patch.object(mod, "root_fd", wraps=mod.root_fd) as spy:
                    with self.assertRaises(mod.Rejected):
                        mod.compare("assets", bad, "after.png")
                self.assertEqual(spy.call_count, 0)

    @unittest.skipIf(Image is None, "Pillow not installed")
    def test_symlink_and_fifo_refused(self):
        Image.new("RGB", (16, 12)).save(self.root / "after.png")
        Path("outside").mkdir()
        Image.new("RGB", (16, 12)).save("outside/real.png")
        (self.root / "link.png").symlink_to("../outside/real.png")
        (self.root / "dirlink").symlink_to("../outside", target_is_directory=True)
        os.mkfifo(self.root / "pipe.png")
        for bad in ["link.png", "dirlink/real.png", "pipe.png"]:
            with self.subTest(bad=bad):
                with self.assertRaises(mod.Rejected):
                    mod.compare("assets", bad, "after.png")

    @unittest.skipIf(Image is None, "Pillow not installed")
    def test_root_outside_project_or_symlink_refused(self):
        Path("linkroot").symlink_to("assets", target_is_directory=True)
        with self.assertRaises(OSError):
            mod.compare("linkroot", "before.png", "after.png")
        with self.assertRaises(mod.Rejected):
            mod.compare(str(Path.cwd().parent), "before.png", "after.png")

    @unittest.skipIf(Image is None, "Pillow not installed")
    def test_mutation_detected(self):
        Image.new("RGB", (12, 12)).save(self.root / "before.png")
        Image.new("RGB", (12, 12)).save(self.root / "after.png")
        real_open = Image.open
        injected = [False]
        def mutate(*args, **kwargs):
            opened = real_open(*args, **kwargs)
            if not injected[0]:
                injected[0] = True
                with (self.root / "before.png").open("ab") as f:
                    f.write(b"changed")
            return opened
        with patch.object(Image, "open", side_effect=mutate):
            with self.assertRaisesRegex(mod.Rejected, "changed"):
                mod.compare("assets", "before.png", "after.png")

    def test_duplicate_path_and_optional_dependency(self):
        with self.assertRaises(mod.Rejected):
            mod.compare("assets", "same.png", "same.png")
        with patch.object(mod, "pillow_modules", return_value=None):
            r = mod.compare("assets", "before.png", "after.png")
        self.assertEqual(r["status"], "unavailable")
        self.assertIn("no install", r["reason"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
