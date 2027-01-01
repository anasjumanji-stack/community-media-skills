"""Synthetic leaf chain schedule and actual Blender evaluated continuity."""
import importlib.util
import json
import math
from pathlib import Path
import shutil
import subprocess
import unittest

SCRIPT=Path(__file__).resolve().parents[1]/"skills/blender-leaf-unfurl-study/scripts/study.py"
spec=importlib.util.spec_from_file_location("leaf_study",SCRIPT)
study=importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)
BLENDER=shutil.which("blender")


class LeafTests(unittest.TestCase):
    def test_schedule(self):
        a=study.args_for([])
        self.assertAlmostEqual(study.expected_angle(1,a),math.radians(30))
        self.assertAlmostEqual(study.expected_angle(25,a),math.radians(15))
        self.assertEqual(study.expected_angle(49,a),0)

    def test_wrapped_angle(self):
        self.assertAlmostEqual(study.wrapped_difference(2*math.pi+.2,.2),0)

    def test_invalid_length(self):
        with self.assertRaises(SystemExit):
            study.args_for(["--length","inf"])

    @unittest.skipUnless(BLENDER,"existing Blender not installed")
    def test_actual_chain(self):
        result=subprocess.run([BLENDER,"--background","--factory-startup","--disable-autoexec",
                               "--python-exit-code","2","--python",str(SCRIPT),"--"],
                              stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=60)
        lines=[s for s in result.stdout.splitlines() if s.startswith(study.PREFIX)]
        self.assertEqual(result.returncode,0,(result.stderr+"\n"+"\n".join(lines))[-2000:])
        self.assertEqual(len(lines),1)
        data=json.loads(lines[0][len(study.PREFIX):])
        self.assertTrue(data["checks_passed"])
        self.assertLessEqual(data["max_hinge_gap"],study.TOL)
        self.assertAlmostEqual(data["final_tip_reach"],2,places=4)
        self.assertFalse(data["render_performed"])
        self.assertFalse(data["project_saved"])


if __name__=="__main__":
    unittest.main()
