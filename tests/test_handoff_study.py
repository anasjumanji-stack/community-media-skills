"""Synthetic schedule and real local Blender evaluation smoke tests."""
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "skills/blender-object-handoff-study/scripts/study.py"
spec = importlib.util.spec_from_file_location("handoff_study", SCRIPT)
study = importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)
BLENDER = shutil.which("blender")


class HandoffTests(unittest.TestCase):
    def test_midpoint_contact(self):
        gaps = study.face_gaps(study.positions(25,49,3))
        self.assertAlmostEqual(gaps[0], 0)
        self.assertAlmostEqual(gaps[1], 0)

    def test_all_frames_clearance(self):
        for frame in range(1,50):
            gaps = study.face_gaps(study.positions(frame,49,3))
            self.assertTrue(all(g >= -study.TOLERANCE for g in gaps))
            if frame <= 25:
                self.assertAlmostEqual(gaps[0],0)
            if frame >= 25:
                self.assertAlmostEqual(gaps[1],0)

    def test_eased_endpoints(self):
        first = study.positions(1,49,3)[1]
        second = study.positions(2,49,3)[1]
        middle = study.positions(25,49,3)[1]
        before = study.positions(24,49,3)[1]
        self.assertAlmostEqual(first,-1.5)
        self.assertAlmostEqual(middle,0)
        self.assertLess(second-first, .02)
        self.assertLess(middle-before, .02)

    def test_invalid_frames(self):
        with self.assertRaises(SystemExit):
            study.arguments(["--frames","24"])

    def test_invalid_travel(self):
        with self.assertRaises(SystemExit):
            study.arguments(["--travel","nan"])

    @unittest.skipUnless(BLENDER,"existing Blender not installed")
    def test_blender_handoff(self):
        cmd = [BLENDER,"--background","--factory-startup","--disable-autoexec",
               "--python-exit-code","2","--python",str(SCRIPT),"--",
               "--frames","49","--fps","24","--travel","3"]
        result = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True,
                                text=True, timeout=60, check=False)
        self.assertEqual(result.returncode,0,result.stderr[-1500:])
        lines = [line for line in result.stdout.splitlines() if line.startswith(study.PREFIX)]
        self.assertEqual(len(lines),1)
        report = json.loads(lines[0][len(study.PREFIX):])
        self.assertTrue(report["checks_passed"])
        self.assertEqual(report["midpoint_frame"],25)
        self.assertEqual(report["keyframe_count_per_object"],[147]*3)
        self.assertLessEqual(report["max_position_error"],study.TOLERANCE)
        self.assertFalse(report["project_saved"])
        self.assertFalse(report["render_performed"])

if __name__ == "__main__":
    unittest.main()
