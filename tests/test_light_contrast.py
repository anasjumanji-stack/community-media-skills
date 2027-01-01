"""Synthetic fill-power schedule and actual local render ratio."""
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import unittest
SCRIPT=Path(__file__).resolve().parents[1]/"skills/blender-cinematic-light-contrast-ratio-study/scripts/study.py"
spec=importlib.util.spec_from_file_location("contrast_study",SCRIPT)
study=importlib.util.module_from_spec(spec);spec.loader.exec_module(study)
BLENDER=shutil.which("blender")


class ContrastTests(unittest.TestCase):
    def test_schedule(self):
        a=study.args_for([])
        self.assertAlmostEqual(study.fill_power(1,a),20)
        self.assertAlmostEqual(study.fill_power(25,a),55)
        self.assertAlmostEqual(study.fill_power(49,a),90)
    def test_invalid_fill(self):
        with self.assertRaises(SystemExit):study.args_for(["--fill-low","nan"])
    @unittest.skipUnless(BLENDER,"existing Blender not installed")
    def test_actual_render_ratio(self):
        r=subprocess.run([BLENDER,"--background","--factory-startup","--disable-autoexec","--python-exit-code","2","--python",str(SCRIPT),"--"],
                         stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=90)
        lines=[s for s in r.stdout.splitlines() if s.startswith(study.PREFIX)]
        self.assertEqual(r.returncode,0,(r.stderr+"\n"+"\n".join(lines))[-2000:]);self.assertEqual(len(lines),1)
        data=json.loads(lines[0][len(study.PREFIX):]);self.assertTrue(data["checks_passed"])
        self.assertGreater(data["ratio_decrease"],.1);self.assertEqual(data["max_transform_error"],0)
        self.assertEqual(data["rendered_frame_count"],2);self.assertFalse(data["photometrically_calibrated"]);self.assertFalse(data["project_saved"])
if __name__=="__main__":unittest.main()
