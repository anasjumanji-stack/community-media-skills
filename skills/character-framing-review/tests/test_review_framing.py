import json
import pathlib
import subprocess
import sys
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "review_framing.py"

def run(subjects, **kwargs):
    return subprocess.run([sys.executable, str(SCRIPT)], input=json.dumps({
        "canvas": {"width": 100, "height": 200},
        "shots": [{"id": "one", "subjects": subjects}], **kwargs
    }), text=True, capture_output=True)

def subject(**changes):
    return {"id": "person", "bbox": [20, 20, 80, 180], "action_occlusion": 0, **changes}

class ReviewTests(unittest.TestCase):
    def result(self, subjects, **kwargs):
        p = run(subjects, **kwargs)
        self.assertIn(p.returncode, (0, 1), p.stderr)
        data = json.loads(p.stdout)
        self.assertEqual(p.returncode, int(bool(data["flagged_subject_count"])))
        return data

    def test_inside(self):
        item = self.result([subject()])["subjects"][0]
        self.assertEqual(item["visible_rectangle_fraction"], 1)
        self.assertEqual(item["flags"], [])

    def test_crop_and_action(self):
        x = self.result([subject(bbox=[-20,20,60,180], action_occlusion=.25)])["subjects"][0]
        self.assertEqual(x["visible_rectangle_fraction"], .75)
        self.assertEqual(x["flags"], ["cropped_full_body", "obstructed_action"])

    def test_closeup_allowed_not_outside(self):
        subjects = [subject(intent="close-up", bbox=[-20,20,60,180]),
                    subject(id="other", intent="close-up", bbox=[-90,0,-20,150])]
        items = self.result(subjects)["subjects"]
        self.assertEqual(items[0]["flags"], [])
        self.assertEqual(items[1]["flags"], ["outside_canvas"])

    def test_unknown_and_margin(self):
        x = self.result([subject(bbox=[5,20,60,180], action_occlusion=None)], safe_margin=10)["subjects"][0]
        self.assertEqual(x["flags"], ["safe_margin_risk","action_occlusion_unknown"])

    def test_invalid(self):
        for s in [subject(bbox=[0,0,0,1]), subject(action_occlusion=1.1), subject(bbox=[0,0,1,float("nan")]),
                  subject(intent="wide"), subject(action_occlusion=True)]:
            self.assertEqual(run([s]).returncode, 2)
        self.assertEqual(run([subject(),subject()]).returncode, 2)
        s = subject(); del s["action_occlusion"]
        self.assertEqual(run([s]).returncode, 2)

    def test_opaque_ids(self):
        for uid in ["name with space", "α", "user@example.com", "line\nbreak", "x"*81]:
            p = run([subject(id=uid)])
            self.assertEqual(p.returncode, 2)
            self.assertEqual(json.loads(p.stderr), {"error":"invalid framing metadata"})
        self.assertEqual(run([subject(id="Person_1-2")]).returncode, 0)

    def test_duplicate_raw_or_nonfinite_json(self):
        valid = '{"canvas":{"width":100,"height":200},"shots":[{"id":"s","subjects":[{"id":"p","bbox":[0,0,50,100],"action_occlusion":0}]}]}'
        invalid = [
            valid.replace('"width":100', '"width":100,"width":99'),
            valid.replace('"id":"p"', '"id":"p","id":"q"'),
            valid.replace('"action_occlusion":0', '"action_occlusion":NaN'),
            valid.replace('"action_occlusion":0', '"action_occlusion":Infinity'),
            valid.replace('"action_occlusion":0', '"action_occlusion":1e999')
        ]
        for raw in invalid:
            p = subprocess.run([sys.executable,str(SCRIPT)],input=raw,text=True,capture_output=True)
            self.assertEqual(p.returncode, 2)
            self.assertEqual(p.stdout, "")
            self.assertEqual(json.loads(p.stderr), {"error":"invalid framing metadata"})

    def test_flagged_cli_exit(self):
        self.assertEqual(run([subject()]).returncode, 0)
        for s in [subject(action_occlusion=.5), subject(action_occlusion=None),
                  subject(bbox=[-1,0,10,10])]:
            p = run([s])
            self.assertEqual(p.returncode,1)
            self.assertEqual(p.stderr,"")
            self.assertGreater(json.loads(p.stdout)["flagged_subject_count"],0)

    def test_input_limit(self):
        p = subprocess.run([sys.executable,str(SCRIPT)], input=" "*262145, text=True,capture_output=True)
        self.assertEqual(p.returncode,2)
        self.assertEqual(json.loads(p.stderr), {"error":"invalid framing metadata"})

if __name__ == "__main__":
    unittest.main()
