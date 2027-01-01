"""Synthetic fold schedule and actual Blender hinge continuity."""
import importlib.util
import json
import math
from pathlib import Path
import shutil
import subprocess
import unittest
SCRIPT=Path(__file__).resolve().parents[1]/"skills/blender-curtain-part-reveal-study/scripts/study.py"
spec=importlib.util.spec_from_file_location("curtain_study",SCRIPT)
study=importlib.util.module_from_spec(spec);spec.loader.exec_module(study)
BLENDER=shutil.which("blender")


class CurtainTests(unittest.TestCase):
    def test_delayed_side(self):
        self.assertGreater(study.fold(25,49,65,0),study.fold(25,49,65,1))
        self.assertAlmostEqual(study.fold(49,49,65,1),math.radians(65))
    def test_invalid_fold(self):
        with self.assertRaises(SystemExit):study.args_for(["--fold-deg","nan"])
    @unittest.skipUnless(BLENDER,"existing Blender not installed")
    def test_actual_continuity(self):
        r=subprocess.run([BLENDER,"--background","--factory-startup","--disable-autoexec","--python-exit-code","2","--python",str(SCRIPT),"--"],
                         stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=60)
        lines=[s for s in r.stdout.splitlines() if s.startswith(study.PREFIX)]
        self.assertEqual(r.returncode,0,(r.stderr+"\n"+"\n".join(lines))[-2000:]);self.assertEqual(len(lines),1)
        data=json.loads(lines[0][len(study.PREFIX):]);self.assertTrue(data["checks_passed"])
        self.assertLessEqual(data["max_bottom_hem_gap"],study.TOL);self.assertGreater(data["final_central_gap"],1)
        self.assertFalse(data["render_performed"]);self.assertFalse(data["project_saved"])
if __name__=="__main__":unittest.main()
