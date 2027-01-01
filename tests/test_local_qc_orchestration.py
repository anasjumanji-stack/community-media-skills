import importlib.util,json,tempfile,unittest,os
from pathlib import Path
spec=importlib.util.spec_from_file_location("orchestrator",Path(__file__).resolve().parents[1]/"skills/local-media-qc-orchestrator/scripts/run.py")
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
def data(**kw):
    return {"root":"authorized","video":"sample.mp4","width":720,"height":1280,"fps":"24","display_ratio":"9:16","min_seconds":2,"max_seconds":60,"max_onset":1,
        "cadence_tolerance_ms":"1.0","aspect_tolerance_percent":"0.5","min_lufs":"-60.0","max_lufs":"0.0","max_true_peak":"-0.1",
        "min_overlap_percent":"99","max_start_delta_ms":"80","max_end_delta_ms":"80","max_discontinuity_ms":"5","sample_times":[0.2,4,8],
        "analysis_long_edge":480,"min_laplacian_variance":0,"border_threshold":16,"border_fraction":0.95,"border_extent":0.2,**kw}
class Tests(unittest.TestCase):
    def test_expected_jobs(self):
        self.assertEqual([x[0] for x in m.plan(m.validate(data()))],["preflight","cadence","aspect","loudness","stream_alignment","sharpness","border"])
    def test_fixed_scripts(self):
        self.assertTrue(all(x[1].endswith(".py") and not x[1].startswith("/") for x in m.plan(data())))
    def test_injection(self):
        for value in ("../x","/x","a/.hidden","-i;rm"):
            with self.assertRaises(ValueError):m.validate(data(root=value))
    def test_wrong_extension(self):
        with self.assertRaises(ValueError):m.validate(data(video="x.txt"))
    def test_bad_times(self):
        for values in ([1,1],[60],[],[float("inf")]):
            with self.assertRaises(ValueError):m.validate(data(sample_times=values))
    def test_overflow(self):
        with self.assertRaises(ValueError):m.validate(data(width=5000))
    def test_bad_rate(self):
        with self.assertRaises(ValueError):m.validate(data(fps="1/0"))
    def test_bad_threshold(self):
        with self.assertRaises(ValueError):m.validate(data(min_lufs="10"))
    def test_duplicate(self):
        with self.assertRaises(ValueError):m.parse(b'{"root":"a","root":"b"}')
    def test_path_guards(self):
        with tempfile.TemporaryDirectory(dir=".") as name:
            path=Path(name);(path/"a.mp4").write_bytes(b"synthetic")
            self.assertTrue(m.verify_paths(data(root=path.name,video="a.mp4")).endswith("a.mp4"))
            (path/"link.mp4").symlink_to("a.mp4")
            with self.assertRaises(ValueError):m.verify_paths(data(root=path.name,video="link.mp4"))
if __name__=="__main__":unittest.main()
