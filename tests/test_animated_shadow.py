"""Synthetic blocker motion and actual Blender shadow render smoke test."""
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import unittest

SCRIPT=Path(__file__).resolve().parents[1]/"skills/blender-animated-shadow-study/scripts/study.py"
spec=importlib.util.spec_from_file_location("shadow_study",SCRIPT)
study=importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)
BLENDER=shutil.which("blender")


class ShadowTests(unittest.TestCase):
    def test_path(self):
        self.assertEqual(study.position(1,49),-1.5)
        self.assertEqual(study.position(25,49),0)
        self.assertEqual(study.position(49,49),1.5)

    def test_invalid_frames(self):
        with self.assertRaises(SystemExit):
            study.args_for(["--frames","5"])

    @unittest.skipUnless(BLENDER,"existing Blender not installed")
    def test_actual_shadow(self):
        r=subprocess.run([BLENDER,"--background","--factory-startup","--disable-autoexec",
                          "--python-exit-code","2","--python",str(SCRIPT),"--"],
                         stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=90)
        lines=[s for s in r.stdout.splitlines() if s.startswith(study.PREFIX)]
        self.assertEqual(r.returncode,0,(r.stderr+"\n"+"\n".join(lines))[-2500:])
        self.assertEqual(len(lines),1)
        data=json.loads(lines[0][len(study.PREFIX):])
        self.assertTrue(data["checks_passed"])
        self.assertGreater(data["centroid_shift_pixels"],25)
        self.assertEqual(data["max_fixed_transform_error"],0)
        self.assertEqual(data["rendered_frame_count"],2)
        self.assertFalse(data["project_saved"])


if __name__=="__main__":
    unittest.main()
