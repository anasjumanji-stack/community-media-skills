"""Synthetic focus profile and real local Blender camera-setting evaluation."""
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import unittest

SCRIPT=Path(__file__).resolve().parents[1]/"skills/blender-camera-rack-focus-study/scripts/study.py"
spec=importlib.util.spec_from_file_location("focus_study",SCRIPT)
study=importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)
BLENDER=shutil.which("blender")


class FocusTests(unittest.TestCase):
    def test_schedule(self):
        a=study.args_for([])
        self.assertEqual(study.focus_distance(1,a),3)
        self.assertEqual(study.focus_distance(25,a),5)
        self.assertEqual(study.focus_distance(49,a),7)

    def test_invalid_depths(self):
        with self.assertRaises(SystemExit):
            study.args_for(["--near","4","--far","4"])

    def test_invalid_fstop(self):
        with self.assertRaises(SystemExit):
            study.args_for(["--fstop","nan"])

    @unittest.skipUnless(BLENDER,"existing Blender not installed")
    def test_actual_focus(self):
        r=subprocess.run([BLENDER,"--background","--factory-startup","--disable-autoexec",
                          "--python-exit-code","2","--python",str(SCRIPT),"--"],
                         stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=60)
        lines=[line for line in r.stdout.splitlines() if line.startswith(study.PREFIX)]
        self.assertEqual(r.returncode,0,(r.stderr+"\n"+"\n".join(lines))[-2000:])
        self.assertEqual(len(lines),1)
        data=json.loads(lines[0][len(study.PREFIX):])
        self.assertTrue(data["checks_passed"])
        self.assertAlmostEqual(data["focus_shift"],4,places=5)
        self.assertEqual(data["max_camera_transform_error"],0)
        self.assertLessEqual(data["near_focus_error"],study.TOL)
        self.assertLessEqual(data["far_focus_error"],study.TOL)
        self.assertFalse(data["actual_blur_verified"])
        self.assertFalse(data["render_performed"])
        self.assertFalse(data["project_saved"])


if __name__=="__main__":
    unittest.main()
