"""Synthetic depth projection schedule and real Blender position evaluation."""
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import unittest

SCRIPT=Path(__file__).resolve().parents[1]/"skills/blender-parallax-layer-motion-study/scripts/study.py"
spec=importlib.util.spec_from_file_location("parallax_study",SCRIPT)
study=importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)
BLENDER=shutil.which("blender")


class ParallaxTests(unittest.TestCase):
    def test_progress(self):
        self.assertEqual(study.progress(1,49),0)
        self.assertEqual(study.progress(25,49),.5)
        self.assertEqual(study.progress(49,49),1)

    def test_invalid_scale(self):
        with self.assertRaises(SystemExit):
            study.args_for(["--travel-scale","nan"])

    @unittest.skipUnless(BLENDER,"existing Blender not installed")
    def test_actual_projection(self):
        r=subprocess.run([BLENDER,"--background","--factory-startup","--disable-autoexec",
                          "--python-exit-code","2","--python",str(SCRIPT),"--"],
                         stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=60)
        lines=[line for line in r.stdout.splitlines() if line.startswith(study.PREFIX)]
        self.assertEqual(r.returncode,0,(r.stderr+"\n"+"\n".join(lines))[-2000:])
        self.assertEqual(len(lines),1)
        data=json.loads(lines[0][len(study.PREFIX):])
        self.assertTrue(data["checks_passed"])
        for val,expected in zip(data["world_x_displacements"],study.TRAVELS):
            self.assertAlmostEqual(val,expected,places=5)
        self.assertEqual(data["max_camera_transform_error"],0)
        self.assertFalse(data["render_performed"])


if __name__=="__main__":
    unittest.main()
