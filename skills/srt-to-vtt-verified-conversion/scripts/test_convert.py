import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from convert import convert,parse_srt,parse_generated_vtt,read_srt,MAX_BYTES
SCRIPT=Path(__file__).resolve().with_name("convert.py")

def fixture(line="مرحبا يا صديقي",timing="00:00:01,005 --> 00:00:02,500",index="1"):
    return f"{index}\n{timing}\n{line}\n".encode("utf-8")
class ConversionTests(unittest.TestCase):
    def test_arabic_text_exact(self):
        raw=fixture()
        out,n=convert(raw)
        self.assertEqual(n,1)
        self.assertTrue(out.startswith(b"WEBVTT\n\n"))
        self.assertIn("مرحبا يا صديقي".encode(),out)
        self.assertEqual(parse_srt(raw),parse_generated_vtt(out))
    def test_crlf_bom(self):
        raw=b"\xef\xbb\xbf"+fixture("hello").replace(b"\n",b"\r\n")
        self.assertEqual(parse_srt(raw),parse_generated_vtt(convert(raw)[0]))
        self.assertNotIn(b"\r",convert(raw)[0])
    def test_multiline_whitespace_preserved(self):
        out,_=convert(fixture("  first  \nsecond\tpart"))
        self.assertIn(b"  first  \nsecond\tpart",out)
    def test_no_trailing_newline(self):
        self.assertEqual(convert(fixture().rstrip(b"\n"))[1],1)
    def test_multiple_overlapping_cues(self):
        raw=fixture()+b"\n"+fixture("hello","00:00:02,000 --> 00:00:03,000","2")
        self.assertEqual(convert(raw)[1],2)
    def test_preserve_ids(self):
        self.assertIn("\n007\n".encode(),convert(fixture(index="007"))[0])
    def test_bad_timing(self):
        for t in ("00:60:00,000 --> 00:60:00,001","00:00:02,000 --> 00:00:01,000",
                  "00:00:01.000 --> 00:00:02.000","00:00:01,000 --> 00:00:02,000 position:10%",
                  "00:00:01,000-->00:00:02,000"):
            with self.assertRaises(ValueError):convert(fixture(timing=t))
    def test_order_and_duplicate(self):
        with self.assertRaises(ValueError):convert(fixture()+b"\n"+fixture("again"))
        with self.assertRaises(ValueError):convert(fixture()+b"\n"+fixture("early","00:00:00,000 --> 00:00:01,000","2"))
    def test_unsupported_payload(self):
        for line in ("<font color='red'>hi</font>","hello --> there","hello\n   \nagain","hello\x00"):
            with self.assertRaises(ValueError):convert(fixture(line))
    def test_empty_or_oversized(self):
        for raw in (b"",b"\n\n",b" "*(MAX_BYTES+1),b"\xff"):
            with self.assertRaises((ValueError,UnicodeError)):convert(raw)
    def test_invalid_line_endings(self):
        with self.assertRaises(ValueError):convert(fixture().replace(b"\n",b"\r"))
class LocalFileTests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.previous=os.getcwd();os.chdir(self.t.name)
        Path("source.srt").write_bytes(fixture())
    def tearDown(self):
        os.chdir(self.previous);self.t.cleanup()
    def test_no_mutation_and_cli_stdout(self):
        before=Path("source.srt").read_bytes()
        p=subprocess.run([sys.executable,str(SCRIPT),"source.srt"],capture_output=True,timeout=10)
        self.assertEqual(p.returncode,0);self.assertTrue(p.stdout.startswith(b"WEBVTT"))
        self.assertEqual(Path("source.srt").read_bytes(),before)
        self.assertEqual(list(Path(".").iterdir()),[Path("source.srt")])
    def test_cli_failure_empty(self):
        p=subprocess.run([sys.executable,str(SCRIPT),"missing.srt"],capture_output=True,timeout=10)
        self.assertEqual(p.returncode,2);self.assertEqual(p.stdout,b"")
    def test_symlink_fifo_traversal(self):
        os.symlink("source.srt","link.srt");os.mkfifo("fifo.srt")
        with self.assertRaises(OSError):read_srt("link.srt")
        with self.assertRaises(ValueError):read_srt("fifo.srt")
        with self.assertRaises(ValueError):read_srt("../source.srt")
if __name__=="__main__":unittest.main()
