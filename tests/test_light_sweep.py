"""Synthetic light path math and real tiny Blender endpoint rendering."""
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import unittest

SCRIPT=Path(__file__).resolve().parents[1]/"skills/blender-light-sweep-study/scripts/study.py"
spec=importlib.util.spec_from_file_location("light_study",SCRIPT)
study=importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)
BLENDER=shutil.which("blender")


class LightTests(unittest.TestCase):
    def test_position(self):
        self.assertEqual(study.position(1,49),-2)
        self.assertEqual(study.position(25,49),0)
        self.assertEqual(study.position(49,49),2)

    def test_bad_power(self):
        with self.assertRaises(SystemExit):
            study.args_for(["--power","inf"])

    @unittest.skipUnless(BLENDER,"existing Blender not installed")
    def test_actual_renders(self):
        r=subprocess.run([BLENDER,"--background","--factory-startup","--disable-autoexec",
                          "--python-exit-code","2","--python",str(SCRIPT),"--"],
                         stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=90)
        lines=[line for line in r.stdout.splitlines() if line.startswith(study.PREFIX)]
        self.assertEqual(r.returncode,0,(r.stderr+"\n"+"\n".join(lines))[-2000:])
        self.assertEqual(len(lines),1)
        data=json.loads(lines[0][len(study.PREFIX):])
        self.assertTrue(data["checks_passed"])
        self.assertEqual(data["rendered_frame_count"],2)
        self.assertEqual(data["max_camera_transform_error"],0)
        self.assertLess(data["left_change"],-.04)
        self.assertGreater(data["right_change"],.04)
        self.assertFalse(data["project_saved"])


if __name__=="__main__":
    unittest.main()
