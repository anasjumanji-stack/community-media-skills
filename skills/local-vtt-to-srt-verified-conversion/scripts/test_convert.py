import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from convert import convert,parse_vtt,parse_generated_srt,read_vtt,MAX_BYTES
SCRIPT=Path(__file__).resolve().with_name("convert.py")
def fixture(timing="00:00:01.005 --> 00:00:02.500",line="مرحبا يا صديقي",ident="1"):
    return ("WEBVTT\n\n"+(ident+"\n" if ident is not None else "")+timing+"\n"+line+"\n").encode()
class ConversionTests(unittest.TestCase):
    def test_numbered_exact(self):
        raw=fixture(ident="007")
        out,count,preserved=convert(raw)
        self.assertEqual(count,1);self.assertTrue(preserved)
        self.assertTrue(out.startswith(b"007\n00:00:01,005 --> 00:00:02,500\n"))
        self.assertEqual(parse_vtt(raw)[0],parse_generated_srt(out))
    def test_short_times(self):
        out,_,_=convert(fixture("01:02.123 --> 01:03.000"))
        self.assertIn(b"00:01:02,123 --> 00:01:03,000",out)
    def test_unnumbered_sequence(self):
        raw=fixture(ident=None)+b"\n00:00:03.000 --> 00:00:04.000\nhello\n"
        out,n,preserved=convert(raw)
        self.assertEqual(n,2);self.assertFalse(preserved);self.assertIn(b"\n\n2\n",out)
    def test_crlf_bom_multiline(self):
        raw=b"\xef\xbb\xbf"+fixture(line="  Arabic   \nsecond\tline").replace(b"\n",b"\r\n")
        out,_,_=convert(raw);self.assertIn(b"  Arabic   \nsecond\tline",out);self.assertNotIn(b"\r",out)
    def test_no_terminal_newline(self):self.assertEqual(convert(fixture().rstrip(b"\n"))[1],1)
    def test_overlap_kept(self):
        raw=fixture()+b"\n2\n00:00:02.000 --> 00:00:03.000\nnext\n"
        self.assertEqual(convert(raw)[1],2)
    def test_mixed_and_non_numeric_ids(self):
        with self.assertRaises(ValueError):convert(fixture()+b"\n00:00:03.000 --> 00:00:04.000\nnext")
        with self.assertRaises(ValueError):convert(fixture(ident="cue-a"))
    def test_duplicate_id(self):
        with self.assertRaises(ValueError):convert(fixture()+b"\n01\n00:00:03.000 --> 00:00:04.000\nnext")
    def test_unsupported_headers_blocks_settings(self):
        for raw in (fixture().replace(b"WEBVTT",b"WEBVTT metadata"),
                    fixture().replace(b"\n\n",b"\n\nNOTE demo\n\n",1),
                    fixture().replace(b"\n\n",b"\n\nSTYLE\n::cue {}\n\n",1),
                    fixture(timing="00:01.000 --> 00:02.000 position:50%")):
            with self.assertRaises(ValueError):convert(raw)
    def test_bad_range_and_order(self):
        for t in ("99:60:00.000 --> 99:60:01.000","100:00:00.000 --> 100:00:01.000",
                  "00:02.000 --> 00:01.000","00:01.000 --> 00:02.000 --> 00:03.000"):
            with self.assertRaises(ValueError):convert(fixture(t))
    def test_reject_markup_and_empty(self):
        for raw in (fixture(line="<v Speaker>hi"),fixture(line="a --> b"),fixture(line="a\n  \nb"),b"WEBVTT\n\n",b" "*(MAX_BYTES+1)):
            with self.assertRaises(ValueError):convert(raw)
class FileTests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.previous=os.getcwd();os.chdir(self.t.name)
        Path("source.vtt").write_bytes(fixture())
    def tearDown(self):
        os.chdir(self.previous);self.t.cleanup()
    def test_cli_output_source_unchanged(self):
        before=Path("source.vtt").read_bytes()
        p=subprocess.run([sys.executable,str(SCRIPT),"source.vtt"],capture_output=True,timeout=10)
        self.assertEqual(p.returncode,0);self.assertTrue(p.stdout.startswith(b"1\n00:00:01,005"))
        self.assertEqual(before,Path("source.vtt").read_bytes())
        self.assertEqual(list(Path(".").iterdir()),[Path("source.vtt")])
    def test_failure_empty_stdout(self):
        p=subprocess.run([sys.executable,str(SCRIPT),"missing.vtt"],capture_output=True,timeout=10)
        self.assertEqual(p.returncode,2);self.assertEqual(p.stdout,b"")
    def test_unsafe_files(self):
        os.symlink("source.vtt","link.vtt");os.mkfifo("fifo.vtt")
        with self.assertRaises(OSError):read_vtt("link.vtt")
        with self.assertRaises(ValueError):read_vtt("fifo.vtt")
        with self.assertRaises(ValueError):read_vtt("../source.vtt")
if __name__=="__main__":unittest.main()
