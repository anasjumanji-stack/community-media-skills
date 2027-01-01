"""Synthetic checkerboard, blur, noise and flat frames; no user/protected media."""
import importlib.util
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
import sys
sys.dont_write_bytecode = True
import tempfile
import unittest
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "review.py"
spec = importlib.util.spec_from_file_location("sharp_review", SCRIPT)
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)
try:
    from PIL import Image, ImageFilter
    HAVE_PIL = hasattr(Image, "Resampling")
except ImportError:
    HAVE_PIL = False
HAVE_MEDIA = HAVE_PIL and shutil.which("ffmpeg") and shutil.which("ffprobe") and os.name == "posix"


def checker(size=256):
    return Image.frombytes("L", (size, size), bytes(
        255 if (x // 8 + y // 8) % 2 else 0 for y in range(size) for x in range(size)
    ))


@unittest.skipUnless(HAVE_PIL, "already installed Pillow required")
class MetricTests(unittest.TestCase):
    def test_exact_flat_zero(self):
        img = Image.new("L", (32, 32), 127)
        lap, grad, n = review.statistics(img)
        self.assertEqual((lap, grad, n), (0, 0, 30 * 30))

    def test_controlled_checkerboard_vs_blur(self):
        sharp = checker()
        blurred = sharp.filter(ImageFilter.GaussianBlur(4))
        a = review.analysis_image(sharp.convert("RGB"), 256, Image)
        b = review.analysis_image(blurred.convert("RGB"), 256, Image)
        va, ga, _ = review.statistics(a)
        vb, gb, _ = review.statistics(b)
        self.assertGreater(va, vb * 20)
        self.assertGreater(ga, gb)
        self.assertEqual(a.size, b.size)

    def test_noise_can_create_high_proxy_not_certification(self):
        rng = random.Random(42)
        noise = Image.frombytes("L", (128, 128), bytes(rng.randrange(256) for _ in range(128 * 128)))
        blurred = checker(128).filter(ImageFilter.GaussianBlur(4))
        self.assertGreater(review.statistics(noise)[0], review.statistics(blurred)[0])

    def test_analysis_no_upscale_and_ratio(self):
        p = Image.new("RGB", (256, 128))
        a = review.analysis_image(p, 128, Image)
        self.assertEqual(a.size, (128, 64))
        with self.assertRaises(review.ReviewError):
            review.analysis_image(p, 300, Image)


class ValidationTests(unittest.TestCase):
    def test_parameters(self):
        for args in [([], 256, .01, None), ([0, 0], 256, .01, None),
                     ([1, 0], 256, .01, None), ([0, float("nan")], 256, .01, None),
                     (list(range(21)), 256, .01, None), ([0], 1025, .01, None),
                     ([0], 256, -1, None), ([0], 256, .01, 1.1)]:
            with self.subTest(args=args), self.assertRaises(review.ReviewError):
                review.validate(*args)

    def test_missing_tools_or_pillow(self):
        with mock.patch.object(review.shutil, "which", return_value=None):
            code, r = review.review(".", "x.mp4", [0], 256, .01)
        self.assertEqual(code, 2)
        self.assertEqual(r["status"], "unavailable")
        with mock.patch.object(review.shutil, "which", return_value="/synthetic/tool"), mock.patch.dict(sys.modules, {"PIL": None}):
            code, r = review.review(".", "x.mp4", [0], 256, .01)
        self.assertEqual(code, 2)
        self.assertEqual(r["reason"], "pillow_unavailable")

    @unittest.skipUnless(os.name == "posix", "safe POSIX descriptors required")
    def test_path_size_and_symlink_safety(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p / "normal.mp4").write_bytes(b"x")
            (p / "link.mp4").symlink_to(p / "normal.mp4")
            os.mkfifo(p / "pipe.mp4")
            with (p / "large.mp4").open("wb") as out:
                out.truncate(review.MAX_FILE + 1)
            for name in ("link.mp4", "pipe.mp4", "large.mp4", "../normal.mp4",
                         str(p / "normal.mp4"), ".hidden.mp4"):
                with self.subTest(name=name), self.assertRaises(review.ReviewError):
                    review.open_video(p, name)


@unittest.skipUnless(HAVE_MEDIA, "already installed FFmpeg, FFprobe, Pillow required")
class VideoTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def video(self):
        a = checker().convert("RGB")
        b = checker().filter(ImageFilter.GaussianBlur(4)).convert("RGB")
        raw = a.tobytes() * 4 + b.tobytes() * 4
        path = self.root / "mixed.mp4"
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "rawvideo",
                        "-pix_fmt", "rgb24", "-s", "256x256", "-r", "4", "-i", "pipe:0",
                        "-c:v", "libx264", "-crf", "12", "-threads", "1", "-pix_fmt", "yuv420p",
                        str(path)], input=raw, check=True, timeout=15)
        return path

    def test_actual_sharp_blurred_samples_flag_and_no_writes(self):
        p = self.video()
        old = p.read_bytes()
        before = set(self.root.iterdir())
        code, r = review.review(self.root, p.name, [.5, 1.5], 256, .01)
        self.assertEqual(code, 1, r)
        self.assertEqual(r["summary"]["measured_frames"], 2)
        self.assertEqual(r["summary"]["frames_below_threshold"], 1)
        a, b = r["frames"]
        self.assertEqual(a["status"], "measured")
        self.assertEqual(b["status"], "review")
        self.assertGreater(a["laplacian_variance_normalized"], b["laplacian_variance_normalized"] * 10)
        self.assertEqual(p.read_bytes(), old)
        self.assertEqual(set(self.root.iterdir()), before)

    def test_actual_frame_gradient_threshold_and_all_pass_at_zero(self):
        p = self.video()
        code, r = review.review(self.root, p.name, [.5, 1.5], 256, 0, 0)
        self.assertEqual(code, 0, r)
        self.assertEqual(r["summary"]["frames_below_threshold"], 0)
        self.assertGreater(r["frames"][0]["mean_gradient_normalized"], r["frames"][1]["mean_gradient_normalized"])
        code, r = review.review(self.root, p.name, [.5], 256, 0, 1)
        self.assertEqual(code, 1, r)
        self.assertIn("mean_gradient_below_minimum", r["frames"][0]["flags"])

    def test_upscale_outside_duration_and_corrupt(self):
        p = self.video()
        code, r = review.review(self.root, p.name, [.5], 300, .01)
        self.assertEqual(code, 2)
        self.assertEqual(r["frames"][0]["reason"], "analysis_would_require_upsampling")
        code, r = review.review(self.root, p.name, [.5, 3], 256, .01)
        self.assertEqual(code, 2)
        self.assertEqual(r["reason"], "sample_outside_video_duration")
        (self.root / "bad.mp4").write_bytes(b"not an MP4")
        code, r = review.review(self.root, "bad.mp4", [.5], 256, .01)
        self.assertEqual(code, 2)

    def test_missing_sample_fails_even_if_first_passes(self):
        p = self.video()
        original = review.extract
        calls = []
        def fail_second(*args, **kwargs):
            calls.append(1)
            if len(calls) == 2:
                raise review.ReviewError("frame_extraction_failed")
            return original(*args, **kwargs)
        with mock.patch.object(review, "extract", side_effect=fail_second):
            code, r = review.review(self.root, p.name, [.5, 1.5], 256, .01)
        self.assertEqual(code, 2)
        self.assertEqual(r["reason"], "one_or_more_samples_incomplete")
        self.assertEqual(r["summary"]["measured_frames"], 1)

    def test_cli_json(self):
        p = self.video()
        r = subprocess.run([sys.executable, str(SCRIPT), "--root", str(self.root),
                            "--video", p.name, "--times", ".5", "1.5",
                            "--analysis-long-edge", "256", "--min-laplacian-variance", ".01"],
                           stdout=subprocess.PIPE, check=False, timeout=20)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertEqual(json.loads(r.stdout)["summary"]["frames_below_threshold"], 1)


if __name__ == "__main__":
    unittest.main()
