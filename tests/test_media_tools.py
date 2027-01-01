"""Synthetic-only offline tests. Media fixtures are temporary, never committed."""
import importlib.util
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


preflight = load("preflight", ROOT/"skills/local-video-preflight/scripts/preflight.py")
audit = load("audit", ROOT/"skills/scene-motion-audit/scripts/audit.py")


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "offline FFmpeg required")
class TestOfflineMediaSkills(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        cls.good = cls.root/"synthetic-moving.mp4"
        cls.static = cls.root/"synthetic-still.mp4"
        cls.silent = cls.root/"synthetic-no-audio.mp4"
        cls.reference = cls.root/"synthetic-reference.wav"
        cls.altered = cls.root/"synthetic-unmatched.wav"
        # Diagnostic sine signal, not music; all video and audio generated from test filters.
        cls.make(["-f","lavfi","-i","sine=frequency=439:sample_rate=16000:duration=4",
                  "-af","adelay=200|200,atrim=duration=4","-c:a","pcm_s16le",str(cls.reference)])
        cls.make(["-f","lavfi","-i","sine=frequency=701:sample_rate=16000:duration=4",
                  "-c:a","pcm_s16le",str(cls.altered)])
        cls.make(["-f","lavfi","-i","testsrc2=size=320x180:rate=24:duration=4",
                  "-i",str(cls.reference),"-c:v","libx264","-pix_fmt","yuv420p",
                  "-c:a","aac","-t","4",str(cls.good)])
        cls.make(["-f","lavfi","-i","color=c=blue:size=320x180:rate=24:duration=4",
                  "-i",str(cls.reference),"-c:v","libx264","-pix_fmt","yuv420p",
                  "-c:a","aac","-t","4",str(cls.static)])
        cls.make(["-f","lavfi","-i","testsrc2=size=320x180:rate=24:duration=1",
                  "-c:v","libx264","-pix_fmt","yuv420p","-an",str(cls.silent)])

    @classmethod
    def make(cls,args):
        subprocess.run(["ffmpeg","-v","error","-y",*args],check=True,
                       stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=45)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_preflight_valid(self):
        r=preflight.inspect(self.good,width=320,height=180,min_seconds=3.9,max_seconds=4.1,
                            min_fps=24,max_onset=.5,reference=self.reference)
        self.assertEqual(r["technical_status"],"PASS",r)
        self.assertTrue(r["full_decode_passed"])
        self.assertEqual(r["publication_status"],"NOT_ASSESSED")
        self.assertGreater(r["reference_audio"]["zero_lag_mono_correlation"],.98)
        self.assertGreater(r["audio"]["onset_20ms_rms_minus35_dbfs_seconds"],.1)
        self.assertNotIn(str(self.root),json.dumps(r))

    def test_preflight_wrong_size(self):
        r=preflight.inspect(self.good,width=720,height=1280)
        self.assertEqual(r["technical_status"],"FAIL")
        self.assertIn("Unexpected width.",r["errors"])

    def test_preflight_missing_audio(self):
        r=preflight.inspect(self.silent)
        self.assertEqual(r["technical_status"],"FAIL")
        self.assertIn("Expected exactly one audio stream.",r["errors"])

    def test_preflight_reference_mismatch(self):
        r=preflight.inspect(self.good,reference=self.altered)
        self.assertEqual(r["technical_status"],"FAIL")
        self.assertFalse(r["reference_audio"]["screen_pass"])

    def test_preflight_late_onset(self):
        r=preflight.inspect(self.good,max_onset=.05)
        self.assertEqual(r["technical_status"],"FAIL")

    def test_preflight_missing_local_file(self):
        r=preflight.inspect(self.root/"not-present.mp4")
        self.assertEqual(r["technical_status"],"FAIL")
        self.assertNotIn(str(self.root),json.dumps(r))

    def test_playlist_disguised_as_video_rejected(self):
        fake=self.root/"disguised.mp4"
        fake.write_text("#EXTM3U\nhttps://example.invalid/untrusted.mp4\n")
        self.assertEqual(preflight.inspect(fake)["technical_status"],"FAIL")
        self.assertEqual(audit.inspect(fake)["diagnostic_status"],"FAIL")

    def test_symlink_and_size_caps(self):
        link=self.root/"symlink.mp4"
        link.symlink_to(self.good)
        self.assertEqual(preflight.inspect(link)["technical_status"],"FAIL")
        self.assertEqual(audit.inspect(link)["diagnostic_status"],"FAIL")
        huge=self.root/"oversized.mp4"
        with huge.open("wb") as f:
            f.truncate(preflight.MAX_FILE_BYTES+1)
        self.assertEqual(preflight.inspect(huge)["technical_status"],"FAIL")
        self.assertEqual(audit.inspect(huge)["diagnostic_status"],"FAIL")

    def test_reference_type_and_disguised_playlist_rejected(self):
        ref=self.root/"not-audio.m3u"
        ref.write_text("#EXTM3U\nhttps://example.invalid/untrusted.wav\n")
        self.assertEqual(preflight.inspect(self.good,reference=ref)["technical_status"],"FAIL")
        disguised=self.root/"not-audio.wav"
        disguised.write_text(ref.read_text())
        self.assertEqual(preflight.inspect(self.good,reference=disguised)["technical_status"],"FAIL")

    def test_symlink_parent_rejected_for_media_and_reference(self):
        alias=self.root/"linked-directory"
        actual=self.root/"actual-directory"
        actual.mkdir()
        shutil.copyfile(self.good,actual/"clip.mp4")
        shutil.copyfile(self.reference,actual/"ref.wav")
        alias.symlink_to(actual,target_is_directory=True)
        self.assertEqual(preflight.inspect(alias/"clip.mp4")["technical_status"],"FAIL")
        self.assertEqual(audit.inspect(alias/"clip.mp4")["diagnostic_status"],"FAIL")
        self.assertEqual(preflight.inspect(self.good,reference=alias/"ref.wav")["technical_status"],"FAIL")

    def test_motion_static_review(self):
        r=audit.inspect(self.static,crop=(0,0,1,1),fps=4)
        self.assertEqual(r["diagnostic_status"],"REVIEW_REQUIRED",r)
        self.assertGreater(r["exact_repeated_sample_count"],0)
        self.assertTrue(r["segments"][0]["low_motion_intervals"])
        self.assertEqual(r["publication_status"],"NOT_ASSESSED")

    def test_motion_moving_review(self):
        r=audit.inspect(self.good,crop=(0,0,1,1),fps=4)
        self.assertEqual(r["diagnostic_status"],"REVIEW_REQUIRED",r)
        self.assertGreater(r["segments"][0]["max_adjacent_delta"],.8)
        self.assertLess(r["exact_repeated_sample_count"],r["samples"]-1)
        self.assertNotIn(str(self.root),json.dumps(r))

    def test_motion_declared_segments(self):
        r=audit.inspect(self.good,crop=(0,0,1,1),fps=4,
                        segments=[{"start":0,"end":2},{"start":2,"end":4}])
        self.assertEqual(r["diagnostic_status"],"REVIEW_REQUIRED")
        self.assertEqual(len(r["segments"]),2)
        self.assertEqual(len(r["declared_boundary_samples"]),1)

    def test_motion_bad_segments_fail(self):
        r=audit.inspect(self.good,segments=[{"start":0,"end":3},{"start":2,"end":4}])
        self.assertEqual(r["diagnostic_status"],"FAIL")

    def test_motion_bad_crop_fails(self):
        r=audit.inspect(self.good,crop=(.9,.9,.5,.5))
        self.assertEqual(r["diagnostic_status"],"FAIL")


if __name__ == "__main__":
    unittest.main()
