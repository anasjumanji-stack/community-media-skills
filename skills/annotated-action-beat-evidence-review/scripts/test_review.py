import json
import subprocess
import sys
import unittest
import review as r


def base(observed):
    return json.dumps({"shots":[{"id":"s","span_ms":[0,4000],"beats":[{"id":"contact","window_ms":[1000,1300]},{"id":"release","window_ms":[2500,2800]}]}],"observed":observed}).encode()


def obs(beat,bracket):
    return {"shot_id":"s","beat_id":beat,"bracket_ms":bracket}


class Beat(unittest.TestCase):
    def test_all_inside(self):
        d=r.review(base([obs("contact",[1000,1300]),obs("release",[2600,2600])]))
        self.assertEqual(d["status"],"ALL_BRACKETS_WITHIN_WINDOWS")
        self.assertEqual(d["counts"]["WITHIN_WINDOW"],2)
        self.assertFalse(d["visual_approval"])

    def test_straddles_and_missing(self):
        d=r.review(base([obs("contact",[950,1050])]))
        self.assertEqual(d["status"],"UNKNOWN")
        self.assertEqual([b["reason"] for b in d["beats"]],["bracket_straddles_window_boundary","missing_observation"])

    def test_outside_and_unknown(self):
        d=r.review(base([obs("contact",[1301,1310]),obs("release",None)]))
        self.assertEqual(d["status"],"REVIEW_REQUIRED")
        self.assertEqual(d["counts"],{"WITHIN_WINDOW":0,"OUTSIDE_WINDOW":1,"UNKNOWN":1})

    def test_cross_shot_unknown(self):
        d=r.review(base([obs("contact",[3900,4000])]))
        self.assertEqual(d["beats"][0]["reason"],"observation_bracket_crosses_shot_boundary")

    def test_unexpected_duplicate_or_invalid_bracket(self):
        for rows in ([obs("wrong",[0,1])],[obs("contact",[1,2]),obs("contact",[1,2])],[obs("contact",[2,1])],[obs("release",[True,3])]):
            with self.assertRaises(ValueError):r.review(base(rows))

    def test_plan_overlaps(self):
        d=json.loads(base([]));d["shots"][0]["beats"][1]["window_ms"]=[1300,2500]
        with self.assertRaises(ValueError):r.review(json.dumps(d).encode())

    def test_empty_observations_unknown(self):
        self.assertEqual(r.review(base([]))["counts"]["UNKNOWN"],2)

    def test_cli_and_invalid_input(self):
        argv=[sys.executable,"-B",r.__file__]
        unresolved=subprocess.run(argv,input=base([]),capture_output=True)
        self.assertEqual((unresolved.returncode,json.loads(unresolved.stdout)["status"]),(1,"UNKNOWN"))
        bad=subprocess.run(argv,input=b"{}",capture_output=True)
        self.assertEqual((bad.returncode,json.loads(bad.stdout)["status"]),(2,"INVALID_INPUT"))


if __name__=="__main__":
    unittest.main()
