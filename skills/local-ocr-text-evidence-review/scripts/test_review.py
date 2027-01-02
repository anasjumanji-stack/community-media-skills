import json
import subprocess
import sys
import unittest
import review as r


def evidence(observed, expected, ignore=False, status="available"):
    return json.dumps({"ocr_status":status,"observed_text":observed,
                       "required_fragments":expected,"ignore_arabic_vowels":ignore},
                      ensure_ascii=False).encode()


class Evidence(unittest.TestCase):
    def test_missing_negation(self):
        result=r.review(evidence("تلمس الزر",["لا تلمس الزر"]))
        self.assertEqual(result["status"],"REVIEW_REQUIRED")
        self.assertEqual(result["fragments"][0]["status"],"MISSING")

    def test_reversed_number_range(self):
        self.assertEqual(r.review(evidence("٥–٣ ثوان",["3–5 ثوان"]))["status"],"REVIEW_REQUIRED")
        self.assertEqual(r.review(evidence("13–5",["3–5"]))["status"],"REVIEW_REQUIRED")

    def test_equivalent_digits_nfc_and_vowels(self):
        result=r.review(evidence("أهلاً ٣–۵ ثوانٍ\nلا تلمس",["أهلا 3–5 ثوان","لا تلمس"],True))
        self.assertEqual(result["status"],"ORDERED_FRAGMENTS_MATCHED")
        self.assertFalse(result["visual_approval"])
        self.assertEqual(r.review(evidence("أهلاً",["أهلا"]))["status"],"REVIEW_REQUIRED")

    def test_missing_and_order(self):
        d=r.review(evidence("second first",["first","second","absent"]))
        self.assertEqual([x["status"] for x in d["fragments"]],["MATCHED","NOT_FOUND_IN_ORDER","MISSING"])

    def test_duplicate_lines(self):
        d=r.review(evidence("Cue ٣\nCue 3",["Cue 3"]))
        self.assertEqual((d["status"],d["duplicate_normalized_line_count"]),("REVIEW_REQUIRED",1))

    def test_unavailable_and_empty(self):
        self.assertEqual(r.review(evidence(None,["Expected"],status="unavailable"))["status"],"UNKNOWN")
        self.assertEqual(r.review(evidence("",["Expected"]))["status"],"REVIEW_REQUIRED")
        with self.assertRaises(ValueError):
            r.review(evidence("text",["Expected"],status="unavailable"))

    def test_word_boundary_and_repeated_fragment(self):
        self.assertEqual(r.review(evidence("class",["ass"]))["status"],"REVIEW_REQUIRED")
        self.assertEqual(r.review(evidence("one",["one","one"]))["status"],"REVIEW_REQUIRED")

    def test_cli(self):
        args=[sys.executable,"-B",r.__file__]
        for raw,code,status in [(evidence("Actual",["Actual"]),0,"ORDERED_FRAGMENTS_MATCHED"),
                                (evidence(None,["Actual"],status="unavailable"),1,"UNKNOWN"),
                                (b'{"ocr_status":"available","ocr_status":"unavailable"}',2,"INVALID_INPUT")]:
            d=subprocess.run(args,input=raw,capture_output=True)
            self.assertEqual(d.returncode,code)
            self.assertEqual(json.loads(d.stdout)["status"],status)


if __name__ == "__main__":
    unittest.main()
