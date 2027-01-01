"""Synthetic swatch math and real local compositor render smoke tests."""
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import unittest

SCRIPT=Path(__file__).resolve().parents[1]/"skills/blender-compositor-grade-study/scripts/study.py"
spec=importlib.util.spec_from_file_location("grade_study",SCRIPT)
study=importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)
BLENDER=shutil.which("blender")


class GradeTests(unittest.TestCase):
    def test_metrics(self):
        self.assertAlmostEqual(study.metrics([.2,.2,.2])["luminance_estimate"],.2)
        self.assertAlmostEqual(study.metrics([.2,.5,.1])["chroma_range"],.4)

    def test_invalid_saturation(self):
        with self.assertRaises(SystemExit):
            study.arguments(["--saturation","3"])

    def test_invalid_exposure(self):
        with self.assertRaises(SystemExit):
            study.arguments(["--exposure","nan"])

    def test_report_no_aesthetic_claim(self):
        args=study.arguments([])
        rows=[[.2,.2,.2]]*4
        same=study.report(rows,rows,{"exposure":.5,"contrast":10,"saturation":.75},args)
        self.assertFalse(same["difference_observed"])
        self.assertFalse(same["aesthetic_quality_verified"])

    def run_blender(self,values):
        cmd=[BLENDER,"--background","--factory-startup","--disable-autoexec",
             "--python-exit-code","2","--python",str(SCRIPT),"--"]+values
        result=subprocess.run(cmd,stdin=subprocess.DEVNULL,capture_output=True,text=True,
                              timeout=90,check=False)
        lines=[line for line in result.stdout.splitlines() if line.startswith(study.PREFIX)]
        self.assertEqual(result.returncode,0,(result.stderr+"\n"+"\n".join(lines))[-3000:])
        self.assertEqual(len(lines),1)
        return json.loads(lines[0][len(study.PREFIX):])

    @unittest.skipUnless(BLENDER,"existing Blender not installed")
    def test_actual_grade(self):
        result=self.run_blender(["--exposure",".5","--contrast","10","--saturation",".75"])
        self.assertTrue(result["checks_passed"])
        self.assertTrue(result["difference_observed"])
        self.assertTrue(result["render_performed"])
        self.assertFalse(result["project_saved"])
        self.assertEqual(result["cpu_threads"],2)
        self.assertGreater(result["mean_absolute_rgb_difference"],.005)

    @unittest.skipUnless(BLENDER,"existing Blender not installed")
    def test_actual_neutral(self):
        result=self.run_blender(["--exposure","0","--contrast","0","--saturation","1"])
        self.assertTrue(result["checks_passed"])
        self.assertLess(result["mean_absolute_rgb_difference"],.01)

if __name__=="__main__":
    unittest.main()
