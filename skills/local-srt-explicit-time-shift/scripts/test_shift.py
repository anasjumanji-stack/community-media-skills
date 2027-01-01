import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from shift import parse_srt,uniform_shift,read_srt,MAX_BYTES,MAX_MS
SCRIPT=Path(__file__).resolve().with_name("shift.py")
def fixture(t="00:00:01,500 --> 00:00:03,000",i="1",text="مرحبا"):
    return f"{i}\n{t}\n{text}\n".encode()
class ShiftTests(unittest.TestCase):
    def test_positive(self):
        out,n=uniform_shift(fixture(),250);self.assertEqual(n,1)
        self.assertIn(b"00:00:01,750 --> 00:00:03,250",out)
    def test_negative(self):
        out,_=uniform_shift(fixture(),-500);self.assertIn(b"00:00:01,000 --> 00:00:02,500",out)
    def test_zero(self):self.assertEqual(parse_srt(fixture()),parse_srt(uniform_shift(fixture(),0)[0]))
    def test_id_text_and_duration(self):
        raw=fixture(i="007",text="<i>مرحبا</i>\n  second line\t")
        before=parse_srt(raw)[0];after=parse_srt(uniform_shift(raw,500)[0])[0]
        self.assertEqual(before[0],after[0]);self.assertEqual(before[3],after[3])
        self.assertEqual(before[2]-before[1],after[2]-after[1])
    def test_crlf_bom(self):
        raw=b"\xef\xbb\xbf"+fixture().replace(b"\n",b"\r\n")
        out,_=uniform_shift(raw,-250);self.assertNotIn(b"\r",out)
        self.assertEqual(parse_srt(out)[0][1],1250)
    def test_zero_boundary(self):
        self.assertEqual(parse_srt(uniform_shift(fixture(),-1500)[0])[0][1],0)
    def test_negative_underflow(self):
        with self.assertRaises(ValueError):uniform_shift(fixture(),-1501)
    def test_max_boundary(self):
        raw=fixture(t="99:59:59,000 --> 99:59:59,900")
        self.assertEqual(parse_srt(uniform_shift(raw,99)[0])[0][2],MAX_MS)
        with self.assertRaises(ValueError):uniform_shift(raw,100)
    def test_optional_duration(self):
        uniform_shift(fixture(),500,3500)
        with self.assertRaises(ValueError):uniform_shift(fixture(),501,3500)
    def test_all_or_nothing(self):
        raw=fixture()+b"\n"+fixture(t="00:00:04,000 --> 00:00:05,000",i="2")
        with self.assertRaises(ValueError):uniform_shift(raw,500,5000)
    def test_overlap_kept(self):
        raw=fixture()+b"\n"+fixture(t="00:00:02,000 --> 00:00:04,000",i="2")
        out,_=uniform_shift(raw,20);self.assertEqual(len(parse_srt(out)),2)
    def test_invalid_source_and_offset(self):
        for raw in (b"",b" "*(MAX_BYTES+1),fixture(t="00:60:00,000 --> 00:60:01,000"),fixture()+b"\n"+fixture()):
            with self.assertRaises(ValueError):uniform_shift(raw,0)
        for value in (True,1.5,MAX_MS+1):
            with self.assertRaises(ValueError):uniform_shift(fixture(),value)
class LocalTests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.previous=os.getcwd();os.chdir(self.t.name)
        Path("source.srt").write_bytes(fixture())
    def tearDown(self):
        os.chdir(self.previous);self.t.cleanup()
    def test_cli_no_mutation(self):
        before=Path("source.srt").read_bytes()
        p=subprocess.run([sys.executable,str(SCRIPT),"source.srt","--shift-ms","-250"],capture_output=True,timeout=10)
        self.assertEqual(p.returncode,0);self.assertEqual(parse_srt(p.stdout)[0][1],1250)
        self.assertEqual(Path("source.srt").read_bytes(),before);self.assertEqual(list(Path(".").iterdir()),[Path("source.srt")])
    def test_cli_failure_empty(self):
        p=subprocess.run([sys.executable,str(SCRIPT),"source.srt","--shift-ms","-9000"],capture_output=True,timeout=10)
        self.assertEqual(p.returncode,2);self.assertEqual(p.stdout,b"")
    def test_safe_files(self):
        os.symlink("source.srt","link.srt");os.mkfifo("pipe.srt")
        with self.assertRaises(OSError):read_srt("link.srt")
        with self.assertRaises(ValueError):read_srt("pipe.srt")
        with self.assertRaises(ValueError):read_srt("../source.srt")
if __name__=="__main__":unittest.main()
