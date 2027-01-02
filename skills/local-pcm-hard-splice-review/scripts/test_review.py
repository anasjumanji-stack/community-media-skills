import io
import json
import pathlib
import struct
import subprocess
import sys
import tempfile
import unittest
import wave
import review as r


def wav(values, channels=1, rate=8000):
    stream=io.BytesIO()
    with wave.open(stream,"wb") as w:
        w.setnchannels(channels);w.setsampwidth(2);w.setframerate(rate)
        w.writeframes(struct.pack("<"+"h"*len(values),*values))
    return stream.getvalue()


class Review(unittest.TestCase):
    def test_exact_direct_step_and_slope(self):
        a=r.decode(wav([1,4]));b=r.decode(wav([10,11]))
        d=r.examine(a,b,2,0,0,1)
        self.assertEqual(d["evaluated_pairs"],1)
        self.assertEqual(d["requested"]["worst_abs_join_step"],6)
        self.assertEqual(d["requested"]["worst_slope_change"],5)
        self.assertEqual(d["requested"],d["candidates"][0])

    def test_rank_nearby_continuous_join(self):
        a=r.decode(wav([0,0,100,200]));b=r.decode(wav([200,0,0,100]))
        d=r.examine(a,b,3,0,1,3)
        self.assertEqual(d["requested"]["worst_abs_join_step"],100)
        best=d["candidates"][0]
        self.assertEqual((best["left_end_exclusive"],best["right_start_inclusive"]),(2,1))
        self.assertEqual(best["worst_abs_join_step"],0)
        self.assertEqual(d["evaluated_pairs"],6)

    def test_worst_channel_not_average(self):
        a=r.decode(wav([0,0,0,-300],2));b=r.decode(wav([0,300,0,300],2))
        d=r.examine(a,b,2,0,0,2)["requested"]
        self.assertEqual(d["worst_abs_join_step"],600)
        self.assertEqual(d["channels"][0]["join_step"],0)

    def test_bounds_and_formats(self):
        a=r.decode(wav([1,2,3]))
        for args in [(1,0,0,1),(2,2,0,1),(2,0,129,1),(2,0,0,0),(True,0,0,1)]:
            with self.assertRaises(ValueError):r.examine(a,a,*args)
        with self.assertRaises(ValueError):r.examine(a,r.decode(wav([1,2],rate=16000)),2,0,0,1)

    def test_truncation_and_rails(self):
        with self.assertRaises(ValueError):r.decode(wav([1,2,3])[:-2])
        result=r.examine(r.decode(wav([-32768,-32768])),r.decode(wav([32767,32767])),2,0,0,1)
        self.assertEqual(result["requested"]["worst_abs_join_step"],65535)

    def test_cli_and_unsafe_input(self):
        with tempfile.TemporaryDirectory() as folder:
            root=pathlib.Path(folder);raw=wav([0,1,2,3]);(root/"a.wav").write_bytes(raw);(root/"b.wav").write_bytes(raw)
            args=[sys.executable,"-B",r.__file__,"--root",folder,"--left","a.wav","--right","b.wav","--left-end","2","--right-start","1","--radius","1"]
            ok=subprocess.run(args,capture_output=True)
            self.assertEqual(ok.returncode,0);self.assertTrue(json.loads(ok.stdout)["review_only"])
            self.assertEqual((root/"a.wav").read_bytes(),raw)
            (root/"link.wav").symlink_to(root/"b.wav");args[args.index("b.wav")]="link.wav"
            bad=subprocess.run(args,capture_output=True)
            self.assertEqual(bad.returncode,2);self.assertFalse(json.loads(bad.stdout)["ok"])


if __name__ == "__main__":
    unittest.main()
