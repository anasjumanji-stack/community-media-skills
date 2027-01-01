import importlib.util,math
from pathlib import Path
import sys,tempfile,unittest,wave
S=Path(__file__).resolve().parents[1]/"scripts";sys.path.insert(0,str(S))
spec=importlib.util.spec_from_file_location("band_probe_review",S/"review.py");r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)
def wav(path,frames,width=2,rate=8000):
    with wave.open(str(path),"wb") as w:
        w.setnchannels(len(frames[0]));w.setsampwidth(width);w.setframerate(rate)
        w.writeframes(b"".join(bytes([x+128]) if width==1 else int(x).to_bytes(width,"little",signed=True) for f in frames for x in f))
def tone(hz,i,fs=32768):return int(.45*fs*math.sin(2*math.pi*hz*i/8000))
GROUPS=(("Low",(200.,400.)),("Upper",(1000.,1400.)))
class Tests(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.path=self.root/"test.wav"
    def tearDown(self):self.tmp.cleanup()
    def review_fixture(self,start=0,total=4000,win=2000,groups=GROUPS,floor=-55):return r.review(self.root,"test.wav",start,total,win,groups,floor)
    def test_known_sine_probes_and_switch(self):
        wav(self.path,[(tone(200,i),) for i in range(2000)]+[(tone(1000,i),) for i in range(2000)])
        code,d=self.review_fixture();self.assertEqual(code,0)
        a,b=[x["channels"][0] for x in d["windows"]]
        self.assertEqual(a["highest_mean_proxy_group"],"Low");self.assertEqual(b["highest_mean_proxy_group"],"Upper")
        self.assertGreater(a["groups"][0]["share_of_group_mean_proxies"],.97)
        self.assertGreater(b["groups"][1]["share_of_group_mean_proxies"],.97)
    def test_equal_weight_group_means_and_channel_independence(self):
        wav(self.path,[(tone(200,i),tone(1400,i)) for i in range(4000)])
        code,d=self.review_fixture(groups=(("Low",(200.,)),("Upper",(1000.,1400.))))
        self.assertEqual(code,0)
        a,b=d["windows"][0]["channels"]
        self.assertEqual(a["highest_mean_proxy_group"],"Low");self.assertEqual(b["highest_mean_proxy_group"],"Upper")
    def test_quiet_and_partial_window_unassessable(self):
        wav(self.path,[(0,)]*2000+[(tone(200,i),) for i in range(2000)]+[(0,)]*100)
        code,d=self.review_fixture(total=4100)
        self.assertEqual(code,0);self.assertEqual(d["assessable_channel_windows"],1)
        self.assertEqual(d["windows"][0]["channels"][0]["reason"],"zero_or_below_ac_activity_floor")
        self.assertEqual(d["windows"][-1]["channels"][0]["reason"],"partial_window_too_short_for_declared_probes")
    def test_no_assessable_and_pcm_widths(self):
        wav(self.path,[(1000,)]*4000);code,d=self.review_fixture();self.assertEqual(code,1)
        for w in (1,2,3,4):
            fs=1<<(w*8-1);wav(self.path,[(tone(200,i,fs),) for i in range(4000)],w)
            code,d=self.review_fixture();self.assertEqual(code,0);self.assertEqual(d["windows"][0]["channels"][0]["highest_mean_proxy_group"],"Low")
    def test_invalid_frequency_group_limits(self):
        wav(self.path,[(0,)]*4000)
        for groups in [(("g",(10,)),("h",(200,))),(("g",(200,)),("h",(200,))),
                       (("g",(200,)),("h",(4000,))),(("bad-name",(200,)),("h",(400,)))]:
            with self.subTest(groups=groups),self.assertRaises(r.ReviewError):self.review_fixture(groups=groups)
        self.assertEqual(r.parse_group("Low:125,250"),("Low",(125.,250.)))
    def test_budget_path_and_truncated(self):
        # Eight channels and probes 24, 24000 frames exceed the four-million recurrence budget.
        wav(self.path,[(0,)*8]*24000)
        groups=tuple((f"G{j}",tuple(100+50*(j*8+k) for k in range(8))) for j in range(3))
        with self.assertRaises(r.ReviewError):self.review_fixture(total=24000,win=4000,groups=groups)
        wav(self.path,[(0,)]*4000);(self.root/"link.wav").symlink_to(self.path)
        with self.assertRaises(r.ReviewError):r.review(self.root,"link.wav",0,4000,2000,GROUPS,-55)
        self.path.write_bytes(self.path.read_bytes()[:-2])
        with self.assertRaises(r.ReviewError):self.review_fixture()
if __name__=="__main__":unittest.main()
