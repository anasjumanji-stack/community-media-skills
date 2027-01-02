import json
import subprocess
import sys
import unittest
import review as r

BASE = {"a":[30,30],"b":[90,30],"c":[30,90]}
CURRENT = {"a":[160,70],"b":[160,190],"c":[40,70]}


def row(i,t,s,a):
    return {"index":i,"time_ms":t,"subject":s,"anchors":a}


def doc(rows):
    return json.dumps({"width":320,"height":240,"tolerance_px":0.1,
                       "threshold_px":3,"frames":rows}).encode()


def pair(s,a=CURRENT):
    return doc([row(0,0,[45,45],BASE),row(12,500,s,a)])


class Tests(unittest.TestCase):
    def test_camera_only(self):
        d=r.review(pair([130,100]))
        self.assertEqual(d["status"],"RELATIVE_DISPLACEMENT_BELOW_THRESHOLD")
        self.assertAlmostEqual(d["max_displacement_px"],0)
        self.assertAlmostEqual(d["frames"][1]["scale"],2)
        self.assertAlmostEqual(d["frames"][1]["rotation_degrees"],90)

    def test_relative(self):
        d=r.review(pair([130,110]))
        self.assertEqual(d["status"],"RELATIVE_DISPLACEMENT_AT_OR_ABOVE_THRESHOLD")
        self.assertAlmostEqual(d["max_displacement_px"],5)

    def test_bad_anchor(self):
        self.assertEqual(r.review(pair([130,100],{"a":[160,70],"b":[160,190],"c":[50,70]}))["status"],"UNKNOWN")

    def test_missing(self):
        for a in (None,{"a":[160,70]},{"a":[160,70],"b":[160,190],"d":[40,70]}):
            self.assertEqual(r.review(pair([130,100],a))["status"],"UNKNOWN")
        self.assertEqual(r.review(pair(None))["status"],"UNKNOWN")

    def test_collinear(self):
        d=r.review(doc([row(0,0,[45,45],{"a":[20,20],"b":[40,40],"c":[60,60]}),
                        row(12,500,[130,100],CURRENT)]))
        self.assertEqual(d["reason"],"poorly_conditioned_anchors")

    def test_duplicated_coordinate(self):
        d=r.review(doc([row(0,0,[45,45],dict(BASE,d=[30,30])),
                        row(12,500,[130,100],dict(CURRENT,d=[160,70]))]))
        self.assertEqual(d["reason"],"poorly_conditioned_anchors")

    def test_reflection_residual(self):
        d=r.review(pair([130,100],{"a":[30,30],"b":[90,30],"c":[30,0]}))
        self.assertEqual(d["status"],"UNKNOWN")

    def test_bad_order(self):
        with self.assertRaises(ValueError):
            r.review(doc([row(0,0,[45,45],BASE),row(0,500,[130,100],CURRENT)]))

    def test_cli(self):
        d=subprocess.run([sys.executable,"-B",r.__file__],input=pair(None),capture_output=True)
        self.assertEqual(d.returncode,1)
        self.assertEqual(json.loads(d.stdout)["status"],"UNKNOWN")

    def test_invalid_duplicate_json(self):
        with self.assertRaises(ValueError):
            r.review(b'{"width":320,"width":321}')

if __name__=="__main__":
    unittest.main()
