"""Small-angle schedule math and real local Blender transform evaluation."""
import importlib.util
import json
import math
from pathlib import Path
import shutil
import subprocess
import unittest

SCRIPT=Path(__file__).resolve().parents[1]/"skills/blender-pendulum-motion-study/scripts/study.py"
spec=importlib.util.spec_from_file_location("pendulum_study",SCRIPT)
study=importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)
BLENDER=shutil.which("blender")


class PendulumTests(unittest.TestCase):
    def test_period(self):
        period,intervals,frames=study.timing(1,24,1)
        self.assertAlmostEqual(period,2*math.pi/math.sqrt(9.81))
        self.assertEqual(intervals,48)
        self.assertEqual(frames,49)

    def test_cycle_angle(self):
        amp=math.radians(12)
        self.assertAlmostEqual(study.target_angle(1,48,amp),amp)
        self.assertAlmostEqual(study.target_angle(13,48,amp),0)
        self.assertAlmostEqual(study.target_angle(25,48,amp),-amp)
        self.assertAlmostEqual(study.target_angle(49,48,amp),amp)

    def test_invalid_angle(self):
        with self.assertRaises(SystemExit):
            study.arguments(["--angle-deg","40"])

    def test_invalid_length(self):
        with self.assertRaises(SystemExit):
            study.arguments(["--length","inf"])

    @unittest.skipUnless(BLENDER,"existing Blender not installed")
    def test_actual_blender(self):
        cmd=[BLENDER,"--background","--factory-startup","--disable-autoexec",
             "--python-exit-code","2","--python",str(SCRIPT),"--"]
        result=subprocess.run(cmd,stdin=subprocess.DEVNULL,capture_output=True,text=True,
                              timeout=60,check=False)
        lines=[line for line in result.stdout.splitlines() if line.startswith(study.PREFIX)]
        self.assertEqual(result.returncode,0,(result.stderr+"\n"+"\n".join(lines))[-2000:])
        self.assertEqual(len(lines),1)
        report=json.loads(lines[0][len(study.PREFIX):])
        self.assertTrue(report["checks_passed"])
        self.assertEqual(report["sample_count"],49)
        self.assertLessEqual(report["max_length_error"],study.TOLERANCE)
        self.assertAlmostEqual(report["max_sampled_angle_deg"],12,places=4)
        self.assertFalse(report["physics_verified"])
        self.assertFalse(report["project_saved"])
        self.assertFalse(report["render_performed"])


if __name__=="__main__":
    unittest.main()
