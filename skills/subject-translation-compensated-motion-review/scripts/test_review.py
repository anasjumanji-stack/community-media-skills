import json
import subprocess
import sys
import unittest
import review as r


def row(i,t,s,a):
    return {"index":i,"time_ms":t,"subject":s,"anchors":a}


def data(rows,mode="point"):
    return json.dumps({"width":320,"height":240,"subject_mode":mode,"anchor_tolerance_px":0.5,"motion_threshold_px":3,"frames":rows}).encode()

BASE={"a":[20,20],"b":[220,160]}
SHIFT={"a":[30,24],"b":[230,164]}


class Motion(unittest.TestCase):
    def test_translation_only(self):
        d=r.review(data([row(0,0,[100,80],BASE),row(12,500,[110,84],SHIFT)]))
        self.assertEqual(d["status"],"RELATIVE_DISPLACEMENT_BELOW_THRESHOLD")
        self.assertEqual(d["max_relative_displacement_px"],0)
        self.assertFalse(d["visual_approval"])

    def test_relative_motion(self):
        d=r.review(data([row(0,0,[100,80],BASE),row(12,500,[113,84],SHIFT)]))
        self.assertEqual(d["status"],"RELATIVE_DISPLACEMENT_AT_OR_ABOVE_THRESHOLD")
        self.assertEqual(d["max_relative_displacement_px"],3)
        self.assertEqual(d["sampled_relative_path_px"],3)

    def test_bbox_center(self):
        d=r.review(data([row(0,0,[90,70,110,90],BASE),row(12,500,[103,74,123,94],SHIFT)],"bbox"))
        self.assertEqual(d["max_relative_displacement_px"],3)

    def test_unstable_anchor(self):
        d=r.review(data([row(0,0,[100,80],BASE),row(12,500,[113,84],{"a":[30,24],"b":[232,164]})]))
        self.assertEqual((d["status"],d["reason"]),("UNKNOWN","anchors_inconsistent_with_translation"))

    def test_lost_or_mismatched_anchor(self):
        for a in (None,{"a":[30,24]}, {"a":[30,24],"c":[230,164]}):
            self.assertEqual(r.review(data([row(0,0,[100,80],BASE),row(12,500,[113,84],a)]))["status"],"UNKNOWN")
        self.assertEqual(r.review(data([row(0,0,[100,80],BASE),row(12,500,None,SHIFT)]))["status"],"UNKNOWN")

    def test_bad_frame_or_time(self):
        for i,t in [(0,500),(12,0),(12,-1)]:
            with self.assertRaises(ValueError):
                r.review(data([row(0,0,[100,80],BASE),row(i,t,[113,84],SHIFT)]))

    def test_close_anchors_unknown(self):
        d=r.review(data([row(0,0,[100,80],{"a":[20,20],"b":[20,21]}),row(12,500,[113,84],SHIFT)]))
        self.assertEqual(d["reason"],"anchors_not_well_separated")

    def test_cli_unknown(self):
        cmd=[sys.executable,"-B",r.__file__]
        d=subprocess.run(cmd,input=data([row(0,0,[100,80],BASE),row(12,500,None,SHIFT)]),capture_output=True)
        self.assertEqual(d.returncode,1)
        self.assertEqual(json.loads(d.stdout)["status"],"UNKNOWN")


if __name__=="__main__":
    unittest.main()
