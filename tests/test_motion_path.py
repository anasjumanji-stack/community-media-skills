"""Synthetic path metrics and actual Blender sampled position tests."""
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import unittest

SCRIPT=Path(__file__).resolve().parents[1]/"skills/blender-motion-path-sample-review/scripts/study.py"
spec=importlib.util.spec_from_file_location("path_study",SCRIPT)
study=importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)
BLENDER=shutil.which("blender")


class MotionTests(unittest.TestCase):
    def test_summary_stationary(self):
        s=study.summarize([(0,0,0)]*5,.0001,.3)
        self.assertEqual(s["moving_transitions"],0)
        self.assertEqual(s["longest_stationary_transitions"],4)

    def test_summary_discontinuity(self):
        s=study.summarize([(0,0,0),(.1,0,0),(2,0,0)],.0001,.3)
        self.assertEqual(s["large_step_frame_intervals"],[[2,3]])
        self.assertAlmostEqual(s["path_length"],2)

    def test_invalid_frames(self):
        with self.assertRaises(SystemExit):
            study.arguments(["--frames","30"])

    def test_invalid_epsilon(self):
        with self.assertRaises(SystemExit):
            study.arguments(["--epsilon","nan"])

    def run_blender(self,mode):
        cmd=[BLENDER,"--background","--factory-startup","--disable-autoexec",
             "--python-exit-code","2","--python",str(SCRIPT),"--","--mode",mode]
        result=subprocess.run(cmd,stdin=subprocess.DEVNULL,capture_output=True,text=True,
                              timeout=60,check=False)
        self.assertEqual(result.returncode,0,result.stderr[-2000:])
        lines=[line for line in result.stdout.splitlines() if line.startswith(study.PREFIX)]
        self.assertEqual(len(lines),1)
        data=json.loads(lines[0][len(study.PREFIX):])
        self.assertTrue(data["study_evaluation_passed"])
        self.assertLess(data["max_position_readback_error"],1e-5)
        self.assertFalse(data["render_performed"])
        self.assertFalse(data["project_saved"])
        return data

    @unittest.skipUnless(BLENDER,"existing Blender not installed")
    def test_actual_smooth(self):
        result=self.run_blender("smooth")
        self.assertEqual(result["classification"],"object_motion")
        self.assertGreater(result["object"]["path_length"],3)
        self.assertFalse(result["object_large_step_review"])

    @unittest.skipUnless(BLENDER,"existing Blender not installed")
    def test_actual_camera_only(self):
        result=self.run_blender("camera-only")
        self.assertEqual(result["classification"],"camera_only")
        self.assertEqual(result["object"]["moving_transitions"],0)
        self.assertGreater(result["camera"]["moving_transitions"],0)

    @unittest.skipUnless(BLENDER,"existing Blender not installed")
    def test_actual_jump(self):
        result=self.run_blender("jump")
        self.assertEqual(result["classification"],"object_motion")
        self.assertTrue(result["object_large_step_review"])
        self.assertIn([24,25],result["object"]["large_step_frame_intervals"])

if __name__=="__main__":
    unittest.main()
