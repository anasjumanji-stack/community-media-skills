"""Synthetic rail schedule and actual evaluated Blender location constraint."""
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import unittest

SCRIPT=Path(__file__).resolve().parents[1]/"skills/blender-sliding-panel-motion-study/scripts/study.py"
spec=importlib.util.spec_from_file_location("panel_study",SCRIPT)
study=importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)
BLENDER=shutil.which("blender")


class PanelTests(unittest.TestCase):
    def test_overshoot_commands(self):
        a=study.args_for([])
        self.assertLess(study.command(1,a)[0],0)
        self.assertEqual(study.command(7,a)[0],0)
        self.assertEqual(study.command(31,a)[0],2)
        self.assertGreater(study.command(37,a)[0],2)

    def test_invalid_travel(self):
        with self.assertRaises(SystemExit):
            study.args_for(["--travel","nan"])

    @unittest.skipUnless(BLENDER,"existing Blender not installed")
    def test_actual_constraint(self):
        r=subprocess.run([BLENDER,"--background","--factory-startup","--disable-autoexec",
                          "--python-exit-code","2","--python",str(SCRIPT),"--"],
                         stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=60)
        lines=[s for s in r.stdout.splitlines() if s.startswith(study.PREFIX)]
        self.assertEqual(r.returncode,0,(r.stderr+"\n"+"\n".join(lines))[-2000:])
        self.assertEqual(len(lines),1)
        data=json.loads(lines[0][len(study.PREFIX):])
        self.assertTrue(data["checks_passed"])
        self.assertAlmostEqual(data["evaluated_min_x"],0,places=5)
        self.assertAlmostEqual(data["evaluated_max_x"],2,places=5)
        self.assertLessEqual(data["max_axis_error"],study.TOL)
        self.assertFalse(data["project_saved"])


if __name__=="__main__":
    unittest.main()
