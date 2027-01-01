"""Synthetic modulation bounds and real tiny Blender luminance check."""
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import unittest

SCRIPT=Path(__file__).resolve().parents[1]/"skills/blender-lantern-light-flicker-study/scripts/study.py"
spec=importlib.util.spec_from_file_location("lantern_study",SCRIPT)
study=importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)
BLENDER=shutil.which("blender")


class LanternTests(unittest.TestCase):
    def test_power_bounds(self):
        a=study.args_for([])
        values=[study.energy(f,a) for f in range(1,a.frames+1)]
        self.assertGreaterEqual(min(values),a.power*(1-a.fraction))
        self.assertLessEqual(max(values),a.power*(1+a.fraction))
        self.assertGreater(max(values)-min(values),0)

    def test_invalid_frequency(self):
        with self.assertRaises(SystemExit):
            study.args_for(["--frequency","5"])

    @unittest.skipUnless(BLENDER,"existing Blender not installed")
    def test_actual_renders(self):
        r=subprocess.run([BLENDER,"--background","--factory-startup","--disable-autoexec",
                          "--python-exit-code","2","--python",str(SCRIPT),"--"],
                         stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=90)
        lines=[s for s in r.stdout.splitlines() if s.startswith(study.PREFIX)]
        self.assertEqual(r.returncode,0,(r.stderr+"\n"+"\n".join(lines))[-2000:])
        self.assertEqual(len(lines),1)
        data=json.loads(lines[0][len(study.PREFIX):])
        self.assertTrue(data["checks_passed"])
        self.assertGreater(data["luminance_increase"],.005)
        self.assertEqual(data["max_transform_error"],0)
        self.assertFalse(data["photosensitivity_safety_verified"])
        self.assertEqual(data["rendered_frame_count"],2)
        self.assertFalse(data["project_saved"])


if __name__=="__main__":
    unittest.main()
