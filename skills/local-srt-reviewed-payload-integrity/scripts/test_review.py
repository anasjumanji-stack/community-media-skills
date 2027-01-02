import json
import subprocess
import sys
import unittest
import review as r


def cue(i,text,start="00:00:00,000",end="00:00:02,000"):
    return f"{i}\n{start} --> {end}\n{text}\n"


def doc(a,b):
    return json.dumps({"approved_srt":a,"revised_srt":b},ensure_ascii=False).encode()


class Tests(unittest.TestCase):
    def test_timing_only(self):
        a=cue(1,"لا تلمس الزر")
        b=cue(1,"لا تلمس الزر","00:00:01,000","00:00:03,000")
        d=r.review(doc(a,b))
        self.assertEqual(d["status"],"PAYLOAD_MATCHED")
        self.assertEqual(len(d["changed_timing_ordinals"]),1)
        self.assertFalse(d["visual_approval"])

    def test_negation_digits_and_punctuation(self):
        for a,b in [("لا تلمس","تلمس"),("٣–٥","٥–٣"),("Wait?","Wait!")]:
            self.assertEqual(r.review(doc(cue(1,a),cue(1,b)))["status"],"REVIEW_REQUIRED")

    def test_reflow_whitespace_unicode_and_markup(self):
        for a,b in [("one two","one\ntwo"),("word ","word"),("أ","ا\u0654"),("abc","abc\u200f"),("<i>word</i>","word")]:
            self.assertEqual(len(r.review(doc(cue(1,a),cue(1,b)))["changed_payload_ordinals"]),1)

    def test_missing_added_and_id_literal(self):
        a=cue("01","a")+"\n"+cue("2","b")
        b=cue("1","a")+"\n"+cue("3","b")
        d=r.review(doc(a,b))
        self.assertEqual(d["missing_approved_ordinals"],[1,2])
        self.assertEqual(d["added_revised_ordinals"],[1,2])

    def test_reordered_common(self):
        a=cue(1,"a")+"\n"+cue(2,"b")
        b=cue(2,"b")+"\n"+cue(1,"a")
        self.assertFalse(r.review(doc(a,b))["common_order_matches"])

    def test_crlf_bom_and_unknown(self):
        a=cue(1,"text")
        self.assertEqual(r.review(doc(a,"\ufeff"+a.replace("\n","\r\n")))["status"],"PAYLOAD_MATCHED")
        self.assertEqual(r.review(doc(a,None))["status"],"UNKNOWN")

    def test_invalid_track(self):
        a=cue(1,"a")
        for b in ("bad",cue("01","a")+"\n"+cue(1,"b"),cue(1,"a","00:00:03,000","00:00:02,000"),
                  cue(1,"a","00:00:02,000","00:00:03,000")+"\n"+cue(2,"b")):
            with self.assertRaises(ValueError):
                r.review(doc(a,b))

    def test_redaction_and_cli(self):
        a=cue(1,"sensitive placeholder")
        x=subprocess.run([sys.executable,"-B",r.__file__],input=doc(a,None),capture_output=True)
        self.assertEqual(x.returncode,1)
        self.assertEqual(json.loads(x.stdout)["status"],"UNKNOWN")
        x=subprocess.run([sys.executable,"-B",r.__file__],input=doc(a,cue(1,"changed")),capture_output=True)
        self.assertEqual(x.returncode,1)
        self.assertNotIn(b"sensitive placeholder",x.stdout)
        self.assertNotIn(b'"changed"',x.stdout)
        self.assertEqual(subprocess.run([sys.executable,"-B",r.__file__],input=b"{}",capture_output=True).returncode,2)

if __name__=="__main__":
    unittest.main()
