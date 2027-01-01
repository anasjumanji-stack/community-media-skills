"""Synthetic rectangle overlap and actual Blender geometric reveal."""
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import unittest

SCRIPT=Path(__file__).resolve().parents[1]/"skills/blender-camera-fixed-focal-reveal-study/scripts/study.py"
spec=importlib.util.spec_from_file_location("fixed_reveal",SCRIPT)
study=importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)
BLENDER=shutil.which("blender")


class RevealTests(unittest.TestCase):
    def test_overlap_math(self):
        t=[.2,.8,.2,.8]
        self.assertAlmostEqual(study.coverage(t,[0,1,0,1]),1)
        self.assertAlmostEqual(study.coverage(t,[.5,.9,.2,.8]),.5)
        self.assertEqual(study.coverage(t,[.9,1,.9,1]),0)

    def test_invalid_travel(self):
        with self.assertRaises(SystemExit):
            study.args_for(["--travel","nan"])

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
        self.assertAlmostEqual(data["initial_coverage_proxy"],1)
        self.assertAlmostEqual(data["final_coverage_proxy"],0)
        self.assertEqual(data["max_camera_error"],0)
        self.assertFalse(data["rendered_visibility_verified"])
        self.assertFalse(data["project_saved"])


if __name__=="__main__":
    unittest.main()
