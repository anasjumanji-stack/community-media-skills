import io
import json
import subprocess
import sys
import unittest
from pathlib import Path
from review import review


def manifest(polys):
    return {"schema_version":1,"canvas":{"width_px":100,"height_px":100},"safe_regions":{"safe":{"polygon":[[10,10],[90,10],[90,90],[10,90]]}},"shots":[{"id":"scene","safe_region_id":"safe","overlays":[{"id":name,"polygon":points} for name,points in polys]}]}


class ConvexReviewTests(unittest.TestCase):
    def test_inside_clockwise(self):
        d=manifest([("caption",[[20,20],[20,40],[40,40],[40,20]])]);r=review(d)
        self.assertEqual(r["status"],"PASS_SUPPLIED_GEOMETRY")
        self.assertEqual(r["shots"][0]["overlays"][0]["safe_region"]["inside_area_px2"],400.)

    def test_rotated_diamond_cut_by_safe_boundary(self):
        d=manifest([("diamond",[[0,50],[20,30],[40,50],[20,70]])]);r=review(d);e=r["shots"][0]["overlays"][0]
        self.assertEqual(e["safe_region"]["outside_area_px2"],100.);self.assertEqual(e["canvas"]["outside_area_px2"],0.)
        self.assertEqual(r["status"],"REVIEW_REQUIRED")

    def test_canvas_crop_and_safe_breach_separate(self):
        e=review(manifest([("x",[[-5,20],[15,20],[15,30],[-5,30]])]))["shots"][0]["overlays"][0]
        self.assertEqual(e["canvas"]["outside_area_px2"],50.);self.assertEqual(e["safe_region"]["outside_area_px2"],150.)

    def test_overlap_and_touch(self):
        a=[[20,20],[40,20],[40,40],[20,40]];b=[[30,30],[50,30],[50,50],[30,50]];c=[[40,20],[50,20],[50,30],[40,30]]
        p=review(manifest([("a",a),("b",b),("c",c)]))["shots"][0]["overlap_pairs"]
        self.assertEqual(p,[{"overlay_a":"a","overlay_b":"b","intersection_area_px2":100.}])

    def test_nonrect_safe_polygon(self):
        d=manifest([("x",[[28,28],[38,28],[38,38],[28,38]])]);d["safe_regions"]["safe"]["polygon"]=[[10,50],[50,10],[90,50],[50,90]]
        e=review(d)["shots"][0]["overlays"][0];self.assertGreater(e["safe_region"]["outside_area_px2"],0.)

    def test_bad_geometry_and_region(self):
        for p in ([[0,0],[10,0],[5,5],[10,10],[0,10]],[[0,0],[10,10],[0,10],[10,0]],[[0,0],[0,0],[10,10]],[[0,0],[5,0],[10,0]]):
            with self.subTest(p=p), self.assertRaises(ValueError): review(manifest([("invalid",p)]))
        d=manifest([("x",[[20,20],[40,20],[40,40],[20,40]])]);d["safe_regions"]["safe"]["polygon"]=[[-1,0],[10,0],[10,10],[-1,10]]
        with self.assertRaises(ValueError):review(d)

    def test_cli_signals_validation_and_review(self):
        script=Path(__file__).with_name("review.py")
        for body,expected in [(b'{"schema_version":1,"schema_version":1}',2),(json.dumps(manifest([("x",[[0,0],[5,0],[5,5],[0,5]])])).encode(),1),(json.dumps(manifest([("x",[[20,20],[30,20],[30,30],[20,30]])])).encode(),0)]:
            p=subprocess.run([sys.executable,str(script)],input=body,capture_output=True);self.assertEqual(p.returncode,expected,p.stdout);self.assertIn("status",json.loads(p.stdout))

if __name__=="__main__":unittest.main()
