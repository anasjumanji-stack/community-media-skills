"""Synthetic pitch timing and actual Blender vertical projection."""
import importlib.util
import json
import math
from pathlib import Path
import shutil
import subprocess
import unittest

SCRIPT=Path(__file__).resolve().parents[1]/"skills/blender-camera-tilt-reveal-study/scripts/study.py"
spec=importlib.util.spec_from_file_location("tilt_study",SCRIPT)
study=importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)
BLENDER=shutil.which("blender")


class TiltTests(unittest.TestCase):
    def test_schedule(self):
        a=study.args_for([])
        self.assertAlmostEqual(study.tilt(1,a),0)
        self.assertAlmostEqual(study.tilt(25,a),math.radians(17.5))
        self.assertAlmostEqual(study.tilt(49,a),math.radians(35))

    def test_invalid_tilt(self):
        with self.assertRaises(SystemExit):
            study.args_for(["--tilt-deg","nan"])

    @unittest.skipUnless(BLENDER,"existing Blender not installed")
    def test_actual_reveal(self):
        r=subprocess.run([BLENDER,"--background","--factory-startup","--disable-autoexec",
                          "--python-exit-code","2","--python",str(SCRIPT),"--"],
                         stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=60)
        lines=[s for s in r.stdout.splitlines() if s.startswith(study.PREFIX)]
        self.assertEqual(r.returncode,0,(r.stderr+"\n"+"\n".join(lines))[-2000:])
        self.assertEqual(len(lines),1)
        data=json.loads(lines[0][len(study.PREFIX):])
        self.assertTrue(data["checks_passed"])
        self.assertEqual(data["max_location_error"],0)
        self.assertGreater(data["high_start_bounds"][2],1)
        self.assertLessEqual(data["high_end_bounds"][3],1)
        self.assertFalse(data["render_performed"])


if __name__=="__main__":
    unittest.main()
