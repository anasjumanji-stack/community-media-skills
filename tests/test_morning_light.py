"""Synthetic RGB timing and actual Blender render proxy measurements."""
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import unittest

SCRIPT=Path(__file__).resolve().parents[1]/"skills/blender-morning-light-temperature-study/scripts/study.py"
spec=importlib.util.spec_from_file_location("morning_light",SCRIPT)
study=importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)
BLENDER=shutil.which("blender")


class MorningTests(unittest.TestCase):
    def test_schedule(self):
        for x,y in zip(study.color(1,49),study.WARM):
            self.assertAlmostEqual(x,y)
        for x,y in zip(study.color(49,49),study.COOL):
            self.assertAlmostEqual(x,y)

    def test_invalid_power(self):
        with self.assertRaises(SystemExit):
            study.args_for(["--power","inf"])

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
        self.assertGreater(data["start_red_minus_blue"],0)
        self.assertLess(data["end_red_minus_blue"],0)
        self.assertEqual(data["max_transform_error"],0)
        self.assertEqual(data["rendered_frame_count"],2)
        self.assertFalse(data["color_temperature_calibrated"])
        self.assertFalse(data["project_saved"])


if __name__=="__main__":
    unittest.main()
