import json
import subprocess
import sys
import unittest
import review as r

PLAN = [{"id":"start","state_id":"closed"},{"id":"middle","state_id":"half"},{"id":"end","state_id":"open"}]


def obs(i,s,f,t,o="lid",c="confirmed"):
    return {"checkpoint_id":i,"object_id":o,"state_id":s,"frame":f,"time_ms":t,"confidence":c}


def doc(rows,plan=PLAN):
    return json.dumps({"object_id":"lid","checkpoints":plan,"observations":rows}).encode()


class Tests(unittest.TestCase):
    def test_all_matches_unsorted_rows(self):
        d=r.review(doc([obs("end","open",20,1000),obs("start","closed",0,0),obs("middle","half",10,500)]))
        self.assertEqual(d["status"],"ALL_CHECKPOINTS_MATCHED")
        self.assertFalse(d["visual_approval"])

    def test_repeated_state(self):
        d=r.review(doc([obs("start","closed",0,0),obs("middle","closed",10,500),obs("end","open",20,1000)]))
        self.assertEqual(d["counts"]["REPEATED_STATE_EVIDENCE"],1)
        self.assertFalse(d["checkpoints"][1]["state_matches"])
        self.assertEqual(d["status"],"REVIEW_REQUIRED")

    def test_wrong_state(self):
        self.assertEqual(r.review(doc([obs("start","wrong",0,0)]))["counts"]["MISMATCH"],1)

    def test_missing_uncertain_identity(self):
        d=r.review(doc([obs("start","closed",0,0,o="other"),obs("middle","half",10,500,c="uncertain")]))
        self.assertEqual(d["counts"]["UNKNOWN"],3)

    def test_unavailable_and_null_evidence(self):
        d=r.review(doc([obs("start",None,None,None,o=None,c="unavailable"),obs("middle",None,10,500)]))
        self.assertEqual(d["status"],"UNKNOWN")

    def test_frame_and_time_reuse(self):
        for f,t in [(0,500),(10,0)]:
            with self.assertRaises(ValueError):
                r.review(doc([obs("start","closed",0,0),obs("middle","half",f,t)]))

    def test_bad_plan_and_duplicates(self):
        with self.assertRaises(ValueError):
            r.review(doc([],plan=[PLAN[0],{"id":"x","state_id":"closed"}]))
        with self.assertRaises(ValueError):
            r.review(doc([obs("start","closed",0,0)]*2))

    def test_unknown_does_not_confirm_continuity(self):
        d=r.review(doc([obs("start","closed",0,0),obs("end","closed",20,1000)]))
        self.assertEqual(d["counts"]["UNKNOWN"],1)
        self.assertEqual(d["counts"]["MISMATCH"],1)
        self.assertEqual(d["counts"]["REPEATED_STATE_EVIDENCE"],0)

    def test_cli(self):
        d=subprocess.run([sys.executable,"-B",r.__file__],input=doc([]),capture_output=True)
        self.assertEqual(d.returncode,1)
        self.assertEqual(json.loads(d.stdout)["status"],"UNKNOWN")
        bad=subprocess.run([sys.executable,"-B",r.__file__],input=b"{}",capture_output=True)
        self.assertEqual(bad.returncode,2)

if __name__=="__main__":
    unittest.main()
