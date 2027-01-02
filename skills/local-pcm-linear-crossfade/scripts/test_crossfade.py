import pathlib
import struct
import subprocess
import sys
import tempfile
import unittest
import crossfade as c


def clip(values, channels=1, rate=8000):
    return c.decode(c.encode(rate, channels, struct.pack("<" + "h" * len(values), *values)))


def samples(result):
    data = c.decode(result)
    return struct.unpack("<" + "h" * (len(data[3]) // 2), data[3])


class Crossfade(unittest.TestCase):
    def test_exact_edges_and_duration(self):
        out = c.crossfade(clip([45, 100, 100, 100]), clip([0, 0, 0, 76]), 3)
        self.assertEqual(samples(out), (45, 100, 50, 0, 76))
        self.assertEqual(c.decode(out)[2], 5)

    def test_stereo_frame_alignment(self):
        out = c.crossfade(clip([1, -2, 100, -100, 100, -100, 100, -100], 2),
                          clip([0, 200, 0, 200, 0, 200, 9, -8], 2), 3)
        self.assertEqual(samples(out), (1, -2, 100, -100, 50, 50, 0, 200, 9, -8))

    def test_full_overlap_rails_and_ties(self):
        self.assertEqual(samples(c.crossfade(clip([-32768]*3), clip([32767]*3), 3)), (-32768,-1,32767))
        self.assertEqual(c.rounded(1, 2), 1)
        self.assertEqual(c.rounded(-1, 2), -1)

    def test_reject_formats_and_overlap(self):
        for n in (0, 1, 5, 2.5, True):
            with self.assertRaises(ValueError):
                c.crossfade(clip([1]*4), clip([2]*4), n)
        with self.assertRaises(ValueError):
            c.crossfade(clip([1]*4), clip([1]*4, rate=16000), 2)

    def test_cli_verified_and_reject_symlink(self):
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            (root/"a.wav").write_bytes(c.encode(8000, 1, struct.pack("<hhh", 1,2,3)))
            (root/"b.wav").write_bytes(c.encode(8000, 1, struct.pack("<hhh", 4,5,6)))
            before = (root/"a.wav").read_bytes()
            cmd = [sys.executable, "-B", c.__file__, "--root", folder, "--left", "a.wav", "--right", "b.wav", "--overlap", "2"]
            good = subprocess.run(cmd, capture_output=True)
            self.assertEqual(good.returncode, 0)
            self.assertEqual(samples(good.stdout), (1,2,5,6))
            self.assertEqual((root/"a.wav").read_bytes(), before)
            (root/"linked.wav").symlink_to(root/"b.wav")
            cmd[cmd.index("b.wav")] = "linked.wav"
            bad = subprocess.run(cmd, capture_output=True)
            self.assertEqual(bad.returncode, 2)
            self.assertEqual(bad.stdout, b"")

    def test_truncation(self):
        raw = c.encode(8000, 1, b"\0" * 8)
        with self.assertRaises(ValueError):
            c.decode(raw[:-2])

if __name__ == "__main__":
    unittest.main()
