import json
import subprocess
import sys
import unittest
import conform as c


def cue(i, a, b, text):
    return f"{i}\n{c.stamp(a)} --> {c.stamp(b)}\n{text}\n"


def manifest(srt, keep, policy="reject"):
    return json.dumps({"srt": srt, "keep": keep, "partial": policy}).encode()


class Conform(unittest.TestCase):
    def test_many_cuts_exact_ms_and_text(self):
        source = cue(12, 100, 300, "<i>Alpha</i>") + "\n" + cue(13, 600, 800, "Removed") + "\n" + cue(14, 1100, 1307, "中文\nالعربية")
        out, r = c.conform(manifest(source, [[0,400], [1000,1700]]))
        self.assertEqual(c.parse_srt(out.decode()), [(100,300,("<i>Alpha</i>",)), (500,707,("中文","العربية"))])
        self.assertEqual((r["dropped_cues"], r["destination_ms"]), (1,1100))
        self.assertTrue(out.startswith(b"1\n"))

    def test_boundary_policy_and_split(self):
        src = cue(1, 50, 350, "same words")
        ranges = [[0,100], [200,400]]
        with self.assertRaises(ValueError):
            c.conform(manifest(src,ranges))
        out,r = c.conform(manifest(src,ranges,"clip"))
        self.assertEqual(c.parse_srt(out.decode()), [(50,100,("same words",)),(100,250,("same words",))])
        self.assertEqual((r["boundary_cues"],r["split_cues"]), (1,1))

    def test_exact_touch_and_rebase(self):
        source = cue(1,0,100,"omitted") + "\n" + cue(2,100,200,"kept")
        out,r=c.conform(manifest(source,[[100,200]]))
        self.assertEqual(c.parse_srt(out.decode()),[(0,100,("kept",))])

    def test_overlaps_and_stable_sort(self):
        source = cue(3,0,300,"first") + "\n" + cue(7,0,200,"second")
        out,_=c.conform(manifest(source,[[0,400]]))
        self.assertEqual(c.parse_srt(out.decode()),[(0,300,("first",)),(0,200,("second",))])

    def test_invalid_maps(self):
        source=cue(1,10,50,"text")
        for mapping in ([], [[0,100],[99,200]], [[0,True]], [[1,1]], [[-1,100]], [[100,200],[0,50]], [[100,200]]):
            with self.assertRaises(ValueError):
                c.conform(manifest(source,mapping))

    def test_invalid_payload_and_duplicate_key(self):
        for raw in (b'{"keep":[],"keep":[]}', manifest("junk",[[0,100]]), manifest(cue(1,0,20,"a") + "\n" + cue(1,20,30,"b"),[[0,100]])):
            with self.assertRaises(ValueError):
                c.conform(raw)

    def test_cli_receipt_and_failure(self):
        args=[sys.executable,"-B",c.__file__]
        ok=subprocess.run(args,input=manifest(cue(1,0,10,"ok"),[[0,20]]),capture_output=True)
        self.assertEqual(ok.returncode,0)
        self.assertEqual(json.loads(ok.stderr)["output_cues"],1)
        bad=subprocess.run(args,input=b"{}",capture_output=True)
        self.assertEqual((bad.returncode,bad.stdout),(2,b""))


if __name__ == "__main__":
    unittest.main()
