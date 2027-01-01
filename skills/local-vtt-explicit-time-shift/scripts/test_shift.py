import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from shift import parse,shift,read_local,MAX_MS,MAX_BYTES
SCRIPT=Path(__file__).resolve().with_name("shift.py")
def fixture(t="00:00:01.500 --> 00:00:03.000",ident="007",text="مرحبا\nsecond"):
    return ("WEBVTT\n\n"+(ident+"\n" if ident is not None else "")+t+"\n"+text+"\n").encode()
class ShiftTests(unittest.TestCase):
    def test_positive(self):
        out,n=shift(fixture(),250);self.assertEqual(n,1);self.assertIn(b"00:00:01.750 --> 00:00:03.250",out)
    def test_negative_short_time(self):
        out,_=shift(fixture("00:01.500 --> 00:03.000"),-500);self.assertIn(b"00:00:01.000 --> 00:00:02.500",out)
    def test_preserve_ids_lines(self):
        src=fixture(text="  مرحبا  \nnext\tline")
        old=parse(src)[0];new=parse(shift(src,100)[0])[0]
        self.assertEqual(old[0],new[0]);self.assertEqual(old[3],new[3]);self.assertEqual(old[2]-old[1],new[2]-new[1])
    def test_unnumbered_stays(self):
        out,_=shift(fixture(ident=None),0);self.assertTrue(out.startswith(b"WEBVTT\n\n00:00:01.500"))
    def test_bom_crlf(self):
        out,_=shift(b"\xef\xbb\xbf"+fixture().replace(b"\n",b"\r\n"),0);self.assertEqual(parse(out),parse(fixture()))
    def test_zero_edge(self):
        self.assertEqual(parse(shift(fixture(),-1500)[0])[0][1],0)
        with self.assertRaises(ValueError):shift(fixture(),-1501)
    def test_max_boundary(self):
        data=fixture("99:59:59.000 --> 99:59:59.900")
        self.assertEqual(parse(shift(data,99)[0])[0][2],MAX_MS)
        with self.assertRaises(ValueError):shift(data,100)
    def test_duration(self):
        shift(fixture(),500,3500)
        with self.assertRaises(ValueError):shift(fixture(),501,3500)
    def test_unsupported_subset(self):
        for data in (fixture().replace(b"WEBVTT",b"WEBVTT metadata"),fixture(ident="abc"),
                     fixture(t="00:01.000 --> 00:02.000 align:start"),fixture(text="<i>hi</i>"),fixture(text="a --> b")):
            with self.assertRaises(ValueError):shift(data,0)
    def test_mixed_and_duplicate_ids(self):
        for suffix in (b"\n00:04.000 --> 00:05.000\nhi",b"\n7\n00:04.000 --> 00:05.000\nhi"):
            with self.assertRaises(ValueError):shift(fixture()+suffix,0)
    def test_overlap(self):
        out,n=shift(fixture()+b"\n8\n00:02.000 --> 00:04.000\nnext",0);self.assertEqual(n,2)
    def test_all_or_nothing(self):
        with self.assertRaises(ValueError):shift(fixture()+b"\n8\n00:04.000 --> 00:05.000\nnext",100,5000)
    def test_bounds(self):
        for raw in (b"",b" "*(MAX_BYTES+1)):
            with self.assertRaises(ValueError):shift(raw,0)
        for value in (True,1.5,MAX_MS+1):
            with self.assertRaises(ValueError):shift(fixture(),value)
class LocalTests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.prior=os.getcwd();os.chdir(self.t.name);Path("source.vtt").write_bytes(fixture())
    def tearDown(self):os.chdir(self.prior);self.t.cleanup()
    def test_cli_no_write(self):
        before=Path("source.vtt").read_bytes();p=subprocess.run([sys.executable,str(SCRIPT),"source.vtt","--shift-ms","250"],capture_output=True,timeout=10)
        self.assertEqual(p.returncode,0);self.assertEqual(parse(p.stdout)[0][1],1750);self.assertEqual(Path("source.vtt").read_bytes(),before)
        self.assertEqual(list(Path(".").iterdir()),[Path("source.vtt")])
    def test_cli_empty_failure(self):
        p=subprocess.run([sys.executable,str(SCRIPT),"source.vtt","--shift-ms","-2000"],capture_output=True,timeout=10)
        self.assertEqual(p.returncode,2);self.assertEqual(p.stdout,b"")
    def test_no_follow(self):
        os.symlink("source.vtt","link.vtt");os.mkfifo("pipe.vtt")
        with self.assertRaises(OSError):read_local("link.vtt")
        with self.assertRaises(ValueError):read_local("pipe.vtt")
        with self.assertRaises(ValueError):read_local("../source.vtt")
if __name__=="__main__":unittest.main()
