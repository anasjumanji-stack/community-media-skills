"""Synthetic mathematical and existing Blender tiny-render tests."""
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import unittest

SCRIPT=Path(__file__).resolve().parents[1]/"skills/blender-depth-fog-study/scripts/study.py"
spec=importlib.util.spec_from_file_location("fog_study",SCRIPT)
study=importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)
BLENDER=shutil.which("blender")


class FogTests(unittest.TestCase):
    def test_formula_zero_density(self):
        self.assertEqual(study.haze_color(9,0),study.BASE)

    def test_formula_monotonic(self):
        colors=[study.haze_color(d,.15)[0] for d in study.DEPTHS]
        self.assertLess(colors[0],colors[1])
        self.assertLess(colors[1],colors[2])
        self.assertLess(colors[-1],study.HAZE[0])

    def test_invalid_density(self):
        with self.assertRaises(SystemExit):
            study.arguments(["--density","nan"])

    def test_failed_separation(self):
        result=study.evaluate([.2,.2,.2],[.4,.4,.4],.15)
        self.assertFalse(result["checks_passed"])

    @unittest.skipUnless(BLENDER,"existing Blender not installed")
    def test_actual_render(self):
        cmd=[BLENDER,"--background","--factory-startup","--disable-autoexec",
             "--python-exit-code","2","--python",str(SCRIPT),"--","--density","0.15"]
        result=subprocess.run(cmd, stdin=subprocess.DEVNULL,capture_output=True,
                              text=True,timeout=90,check=False)
        lines=[line for line in result.stdout.splitlines() if line.startswith(study.PREFIX)]
        self.assertEqual(result.returncode,0,(result.stderr+"\n"+"\n".join(lines))[-2000:])
        self.assertEqual(len(lines),1)
        report=json.loads(lines[0][len(study.PREFIX):])
        self.assertTrue(report["checks_passed"])
        self.assertTrue(report["render_performed"])
        self.assertFalse(report["project_saved"])
        self.assertEqual(report["resolution"],[96,64])
        self.assertEqual(report["cpu_threads"],2)
        self.assertGreater(report["hazed_far_minus_near"],.02)


if __name__=="__main__":
    unittest.main()
