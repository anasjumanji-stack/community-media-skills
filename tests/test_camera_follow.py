"""Synthetic follow path and real Blender projection evaluation."""
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import unittest

SCRIPT=Path(__file__).resolve().parents[1]/"skills/blender-camera-follow-target-study/scripts/study.py"
spec=importlib.util.spec_from_file_location("follow_study",SCRIPT)
study=importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)
BLENDER=shutil.which("blender")


class FollowTests(unittest.TestCase):
    def test_path(self):
        a=study.args_for([])
        self.assertEqual(study.target_position(1,a),(0,0,0))
        self.assertAlmostEqual(study.target_position(49,a)[0],2)

    def test_invalid_travel(self):
        with self.assertRaises(SystemExit):
            study.args_for(["--travel","nan"])

    @unittest.skipUnless(BLENDER,"existing Blender not installed")
    def test_actual_follow(self):
        r=subprocess.run([BLENDER,"--background","--factory-startup","--disable-autoexec",
                          "--python-exit-code","2","--python",str(SCRIPT),"--"],
                         stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=60)
        lines=[s for s in r.stdout.splitlines() if s.startswith(study.PREFIX)]
        self.assertEqual(r.returncode,0,(r.stderr+"\n"+"\n".join(lines))[-2000:])
        self.assertEqual(len(lines),1)
        data=json.loads(lines[0][len(study.PREFIX):])
        self.assertTrue(data["checks_passed"])
        self.assertGreater(data["camera_path_length"],2)
        self.assertLessEqual(data["max_offset_error"],study.TOL)
        self.assertGreaterEqual(data["minimum_normalized_corner_margin"],.1)
        self.assertFalse(data["render_performed"])
        self.assertFalse(data["project_saved"])


if __name__=="__main__":
    unittest.main()
