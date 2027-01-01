import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from split import split,parse,read_local,MAX_BYTES
SCRIPT=Path(__file__).resolve().with_name("split.py")
def cue(i,start,end,text="مرحبا"):
    return f"{i}\n00:00:{start:02},000 --> 00:00:{end:02},000\n{text}\n".encode()
def raw():return cue("05",1,2)+b"\n"+cue("006",2,4,"<i>hello</i>\nsecond")+b"\n"+cue("7",3,5)+b"\n"+cue("9",5,6)
class SplitTests(unittest.TestCase):
    def test_exact_range(self):
        out,count=split(raw(),6,7);self.assertEqual(count,2)
        self.assertEqual(parse(out),parse(raw())[1:3])
        self.assertTrue(out.startswith(b"006\n00:00:02,000"))
    def test_single(self):self.assertEqual(split(raw(),5,5)[1],1)
    def test_no_rebase(self):self.assertEqual(parse(split(raw(),7,7)[0])[0][2],3000)
    def test_missing_mid(self):
        with self.assertRaises(ValueError):split(raw(),7,9)
    def test_interleaved_nonrange(self):
        data=cue("5",1,2)+b"\n"+cue("9",2,3)+b"\n"+cue("6",3,4)
        with self.assertRaises(ValueError):split(data,5,6)
    def test_reordered_ids(self):
        with self.assertRaises(ValueError):split(cue("6",1,2)+b"\n"+cue("5",2,3),5,6)
    def test_validation_outside_selection(self):
        with self.assertRaises(ValueError):split(raw()+b"\nBAD",5,5)
    def test_bom_crlf(self):
        out,_=split(b"\xef\xbb\xbf"+raw().replace(b"\n",b"\r\n"),6,7)
        self.assertEqual(parse(out),parse(raw())[1:3])
    def test_bad_range(self):
        for a,b in ((-1,2),(7,6),(True,5),(0,5000),(4,4)):
            with self.assertRaises(ValueError):split(raw(),a,b)
    def test_invalid_source(self):
        for data in (b"",b" "*(MAX_BYTES+1),cue("5",1,2)+b"\n"+cue("05",2,4)):
            with self.assertRaises(ValueError):split(data,5,5)
class LocalTests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.prior=os.getcwd();os.chdir(self.t.name);Path("source.srt").write_bytes(raw())
    def tearDown(self):os.chdir(self.prior);self.t.cleanup()
    def test_cli_no_write(self):
        before=Path("source.srt").read_bytes()
        p=subprocess.run([sys.executable,str(SCRIPT),"source.srt","--first-id","6","--last-id","7"],capture_output=True,timeout=10)
        self.assertEqual(p.returncode,0);self.assertEqual(parse(p.stdout),parse(before)[1:3]);self.assertEqual(Path("source.srt").read_bytes(),before)
        self.assertEqual(list(Path(".").iterdir()),[Path("source.srt")])
    def test_cli_empty_failure(self):
        p=subprocess.run([sys.executable,str(SCRIPT),"source.srt","--first-id","7","--last-id","9"],capture_output=True,timeout=10)
        self.assertEqual(p.returncode,2);self.assertEqual(p.stdout,b"")
    def test_no_follow(self):
        os.symlink("source.srt","link.srt");os.mkfifo("pipe.srt")
        with self.assertRaises(OSError):read_local("link.srt")
        with self.assertRaises(ValueError):read_local("pipe.srt")
        with self.assertRaises(ValueError):read_local("../source.srt")
if __name__=="__main__":unittest.main()
