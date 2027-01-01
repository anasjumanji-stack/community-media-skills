import importlib.util
from pathlib import Path
import unittest
spec=importlib.util.spec_from_file_location("srtbuild",Path(__file__).resolve().parents[1]/"skills/srt-from-reviewed-cues/scripts/build.py")
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
def cue(a,b,*lines):return {"start_ms":a,"end_ms":b,"lines":list(lines)}
def doc(*c,duration=4000):return {"duration_ms":duration,"cues":list(c)}
class Tests(unittest.TestCase):
    def test_exact(self):
        self.assertEqual(m.build(doc(cue(0,1500,"Hello."),cue(2000,3999,"Next."))),"1\n00:00:00,000 --> 00:00:01,500\nHello.\n\n2\n00:00:02,000 --> 00:00:03,999\nNext.\n\n")
    def test_unicode(self):
        line="مرحبا بالعالم"
        self.assertIn(line,m.build(doc(cue(0,1500,line))))
    def test_combining_preserved(self):
        line="Cafe\u0301"
        self.assertIn(line,m.build(doc(cue(0,1,line))))
    def test_time_format(self):
        self.assertEqual(m.label(3661002),"01:01:01,002")
    def test_touching_allowed(self):
        self.assertIn("2\n",m.build(doc(cue(0,1000,"Hi"),cue(1000,2000,"Go"))))
    def test_overlap(self):
        with self.assertRaises(ValueError):m.build(doc(cue(0,1000,"Hi"),cue(999,2000,"Go")))
    def test_zero_length(self):
        with self.assertRaises(ValueError):m.build(doc(cue(1000,1000,"Hi")))
    def test_beyond(self):
        with self.assertRaises(ValueError):m.build(doc(cue(0,4001,"Hi")))
    def test_injection(self):
        for v in ("<b>Hi</b>","x\ny","x --> y","\u202eHello",""):
            with self.subTest(v=v),self.assertRaises(ValueError):m.build(doc(cue(0,1000,v)))
    def test_two_lines(self):
        self.assertIn("One\nTwo",m.build(doc(cue(0,1000,"One","Two"))))
    def test_too_many_lines(self):
        with self.assertRaises(ValueError):m.build(doc(cue(0,1000,"One","Two","Three")))
    def test_duplicate_keys(self):
        with self.assertRaises(ValueError):m.parse(b'{"duration_ms":1,"duration_ms":2}')
    def test_invalid_bool(self):
        with self.assertRaises(ValueError):m.build(doc(cue(False,1000,"Hi")))
if __name__=="__main__":unittest.main()
