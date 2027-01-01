"""Synthetic door timing and actual evaluated Blender geometry."""
import importlib.util
import json
import math
from pathlib import Path
import shutil
import subprocess
import unittest

SCRIPT=Path(__file__).resolve().parents[1]/"skills/blender-hinged-door-motion-study/scripts/study.py"
spec=importlib.util.spec_from_file_location("door_study",SCRIPT)
study=importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)
BLENDER=shutil.which("blender")


class DoorTests(unittest.TestCase):
    def test_angle_schedule(self):
        a=study.args_for([])
        self.assertEqual(study.angle(1,a),0)
        self.assertAlmostEqual(study.angle(25,a),math.pi/2)
        self.assertAlmostEqual(study.angle(37,a),math.pi/2)
        self.assertEqual(study.angle(61,a),0)

    def test_invalid_angle(self):
        with self.assertRaises(SystemExit):
            study.args_for(["--angle-deg","nan"])

    @unittest.skipUnless(BLENDER,"existing Blender not installed")
    def test_actual_geometry(self):
        result=subprocess.run([BLENDER,"--background","--factory-startup","--disable-autoexec",
                               "--python-exit-code","2","--python",str(SCRIPT),"--"],
                              stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=60)
        lines=[s for s in result.stdout.splitlines() if s.startswith(study.PREFIX)]
        self.assertEqual(result.returncode,0,(result.stderr+"\n"+"\n".join(lines))[-2000:])
        self.assertEqual(len(lines),1)
        data=json.loads(lines[0][len(study.PREFIX):])
        self.assertTrue(data["checks_passed"])
        self.assertAlmostEqual(data["maximum_open_angle_deg"],90,places=4)
        self.assertLessEqual(data["max_hinge_error"],study.TOL)
        self.assertFalse(data["render_performed"])
        self.assertFalse(data["project_saved"])


if __name__=="__main__":
    unittest.main()
