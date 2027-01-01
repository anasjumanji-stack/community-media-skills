"""Synthetic Blender settings smoke and deterministic validation tests."""
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "skills/blender-safe-scene-profile/scripts/check_profile.py"
spec = importlib.util.spec_from_file_location("scene_settings", SCRIPT)
settings = importlib.util.module_from_spec(spec)
spec.loader.exec_module(settings)
BLENDER = shutil.which("blender")
ARGS = ["--width", "720", "--height", "1280", "--fps", "24", "--samples", "32",
        "--threads", "4", "--view-transform", "AgX"]


class SettingsTests(unittest.TestCase):
    def test_valid_args(self):
        parsed = settings.arguments(ARGS)
        self.assertEqual((parsed.width, parsed.height, parsed.fps), (720,1280,24))

    def test_invalid_resolution(self):
        args = ARGS.copy()
        args[1] = "0"
        with self.assertRaises(SystemExit):
            settings.arguments(args)

    def test_invalid_threads(self):
        args = ARGS.copy()
        args[9] = "65"
        with self.assertRaises(SystemExit):
            settings.arguments(args)

    @unittest.skipUnless(BLENDER, "existing Blender executable not installed")
    def test_blender_readback(self):
        cmd = [BLENDER, "--background", "--factory-startup", "--disable-autoexec",
               "--python-exit-code", "2", "--python", str(SCRIPT), "--"] + ARGS
        result = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True,
                                text=True, timeout=60, check=False)
        self.assertEqual(result.returncode, 0, result.stderr[-1000:])
        lines = [line for line in result.stdout.splitlines() if line.startswith(settings.PREFIX)]
        self.assertEqual(len(lines), 1)
        report = json.loads(lines[0][len(settings.PREFIX):])
        self.assertTrue(report["readback_matches"])
        self.assertEqual(report["settings"]["cycles_device"], "CPU")
        self.assertEqual(report["settings"]["threads"], 4)
        self.assertEqual(report["settings"]["view_transform"], "AgX")
        self.assertAlmostEqual(report["aspect_ratio"], .5625)
        self.assertFalse(report["project_saved"])
        self.assertFalse(report["render_performed"])

    @unittest.skipUnless(BLENDER, "existing Blender executable not installed")
    def test_blender_standard_transform(self):
        args = ARGS.copy()
        args[-1] = "Standard"
        cmd = [BLENDER, "--background", "--factory-startup", "--disable-autoexec",
               "--python-exit-code", "2", "--python", str(SCRIPT), "--"] + args
        result = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True,
                                text=True, timeout=60, check=False)
        self.assertEqual(result.returncode, 0, result.stderr[-1000:])
        line = next(line for line in result.stdout.splitlines() if line.startswith(settings.PREFIX))
        self.assertEqual(json.loads(line[len(settings.PREFIX):])["settings"]["view_transform"], "Standard")

if __name__ == "__main__":
    unittest.main()
