"""Synthetic local tests. No real subtitle data or external services."""
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from contextlib import redirect_stdout

SCRIPT = Path(__file__).resolve().parents[1] / "skills/subtitle-timing-audit/scripts/audit.py"
spec = importlib.util.spec_from_file_location("audit_srt", SCRIPT)
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


class TimingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.addCleanup(self.temp.cleanup)
        self.good = "1\n00:00:00,000 --> 00:00:02,000\nHello!\n\n2\n00:00:02,100 --> 00:00:04,100\nA little test.\n"

    def file(self, text, name="track.srt"):
        path = self.root / name
        path.write_text(text, encoding="utf-8")
        return path

    def test_valid(self):
        report, times = audit.audit(self.file(self.good))
        self.assertEqual(report["errors"], [])
        self.assertEqual(report["warnings"], [])
        self.assertEqual(times, [(0, 2000), (2100, 4100)])

    def test_bad_timestamp(self):
        report, _ = audit.audit(self.file(self.good.replace("00:00:02,100", "00:60:02,100")))
        self.assertIn("invalid_timestamp", [x["code"] for x in report["errors"]])

    def test_overlap(self):
        report, _ = audit.audit(self.file(self.good.replace("00:00:02,100", "00:00:01,100")))
        self.assertIn("overlap", [x["code"] for x in report["errors"]])

    def test_order(self):
        report, _ = audit.audit(self.file(self.good.replace("2\n00:00:02,100", "3\n00:00:02,100")))
        self.assertIn("nonsequential_index", [x["code"] for x in report["errors"]])

    def test_zero_duration(self):
        report, _ = audit.audit(self.file(self.good.replace("00:00:04,100", "00:00:02,100")))
        self.assertIn("nonpositive_duration", [x["code"] for x in report["errors"]])

    def test_readability(self):
        report, _ = audit.audit(self.file(self.good.replace("Hello!", "X" * 80)))
        self.assertEqual(report["errors"], [])
        self.assertIn("long_line", [x["code"] for x in report["warnings"]])
        self.assertIn("high_reading_speed", [x["code"] for x in report["warnings"]])

    def test_bound(self):
        report, _ = audit.audit(self.file(self.good), media_ms=4000)
        self.assertIn("past_media_end", [x["code"] for x in report["errors"]])

    def test_cross_track(self):
        _, times = audit.audit(self.file(self.good))
        _, other = audit.audit(self.file(self.good.replace("Hello!", "你好！"), "other.srt"))
        self.assertTrue(audit.compare(times, other)["exact"])
        self.assertFalse(audit.compare(times, other[:1])["exact"])
        self.assertEqual(audit.compare(times, [(0, 2001), other[1]])["mismatched_positions"], [1])

    def test_bom_crlf(self):
        path = self.root / "track.srt"
        path.write_bytes(b"\xef\xbb\xbf" + self.good.replace("\n", "\r\n").encode())
        self.assertFalse(audit.audit(path)[0]["errors"])

    def test_invalid_utf8(self):
        path = self.root / "track.srt"
        path.write_bytes(b"\xff")
        with self.assertRaisesRegex(audit.InputError, "invalid_utf8"):
            audit.audit(path)

    def test_size(self):
        path = self.file("x" * (audit.MAX_BYTES + 1))
        with self.assertRaisesRegex(audit.InputError, "file_too_large"):
            audit.audit(path)

    def test_symlink(self):
        path = self.file(self.good)
        link = self.root / "link.srt"
        link.symlink_to(path)
        with self.assertRaisesRegex(audit.InputError, "symlink"):
            audit.audit(link)

    def test_symlink_parent(self):
        directory = self.root / "real"
        directory.mkdir()
        (directory / "track.srt").write_text(self.good)
        link = self.root / "parent"
        link.symlink_to(directory, target_is_directory=True)
        with self.assertRaisesRegex(audit.InputError, "symlink"):
            audit.audit(link / "track.srt")

    def test_bad_limits(self):
        path = self.file(self.good)
        with redirect_stdout(io.StringIO()) as out:
            code = audit.main([str(path), "--max-cps", "nan"])
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(out.getvalue())["input_error"], "invalid_limits")

    def test_report_no_text_paths(self):
        path = self.file(self.good)
        with redirect_stdout(io.StringIO()) as out:
            code = audit.main([str(path)])
        self.assertEqual(code, 0)
        self.assertNotIn("Hello!", out.getvalue())
        self.assertNotIn(str(path), out.getvalue())


if __name__ == "__main__":
    unittest.main()
