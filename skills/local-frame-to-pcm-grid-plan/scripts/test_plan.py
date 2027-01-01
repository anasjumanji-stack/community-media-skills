import json,subprocess,sys,unittest
from fractions import Fraction
from pathlib import Path
from plan import plan,nearest_up,MAX_JSON
def payload(num,den,rate,b):
    return json.dumps(dict(fps_num=num,fps_den=den,sample_rate=rate,boundaries=b)).encode()
class GridTests(unittest.TestCase):
    def test_integer_rate(self):
        r=plan(payload(24,1,24000,[0,24,48]))
        self.assertEqual(r['pcm_total_frames'],48000)
        self.assertEqual([s['pcm_frames'] for s in r['slots']],[24000,24000])
        self.assertEqual(r['maximum_absolute_boundary_error_samples'],{'num':0,'den':1})
    def test_fractional_ntsc(self):
        r=plan(payload(30000,1001,48000,[0,29,59,90]))
        self.assertEqual([x['pcm_frame'] for x in r['boundaries']],[0,46446,94494,144144])
        self.assertEqual(r['duration_seconds'],{'num':3003,'den':1000})
        self.assertEqual(sum(s['pcm_frames'] for s in r['slots']),144144)
    def test_tie_up(self):
        self.assertEqual(nearest_up(Fraction(3,2)),2)
        self.assertEqual(nearest_up(Fraction(5,2)),3)
        self.assertEqual(nearest_up(Fraction(149,100)),1)
        r=plan(payload(32,1,8001,[0,16,32]))
        self.assertEqual(r['boundaries'][1]['pcm_frame'],4001)
        self.assertEqual(r['boundaries'][1]['signed_error_samples'],{'num':1,'den':2})
    def test_no_cumulative_drift(self):
        r=plan(payload(24000,1001,44100,list(range(1001))))
        self.assertEqual(sum(s['pcm_frames'] for s in r['slots']),r['pcm_total_frames'])
        self.assertEqual(r['pcm_total_frames'],nearest_up(Fraction(1000*44100*1001,24000)))
        self.assertTrue(all(a['pcm_end_frame']==b['pcm_start_frame'] for a,b in zip(r['slots'],r['slots'][1:])))
        for b in r['boundaries']:
            self.assertLessEqual(abs(Fraction(**{'numerator':b['signed_error_samples']['num'],'denominator':b['signed_error_samples']['den']})),Fraction(1,2))
    def test_exact_duration_limit(self):
        self.assertEqual(plan(payload(1,1,8000,[0,7200]))['pcm_total_frames'],57600000)
        with self.assertRaises(ValueError):plan(payload(1,1,8000,[0,7201]))
    def test_normalized_rate(self):
        self.assertEqual(plan(payload(48,2,48000,[0,1]))['fps'],{'num':24,'den':1})
    def test_invalid_declarations(self):
        for b in ([1,2],[0,0],[0,2,1],[0,True],[0,1.5],[0],list(range(1002))):
            with self.assertRaises(ValueError):plan(payload(24,1,48000,b))
        for num,den,rate in ((0,1,8000),(1,0,8000),(241,1,8000),(1,2,8000),(True,1,8000),(24,1,7999),(24,1,192001)):
            with self.assertRaises(ValueError):plan(payload(num,den,rate,[0,1]))
        for raw in (b'',b' '* (MAX_JSON+1),b'{"fps_num":1,"fps_num":2}',b'[]',b'{"extra":1}'):
            with self.assertRaises(ValueError):plan(raw)
    def test_cli_success_and_reject(self):
        script=Path(__file__).resolve().with_name('plan.py')
        a=subprocess.run([sys.executable,str(script)],input=payload(24,1,24000,[0,1]),capture_output=True,check=True)
        self.assertFalse(json.loads(a.stdout)['media_verified'])
        b=subprocess.run([sys.executable,str(script)],input=b'{}',capture_output=True)
        self.assertEqual(b.returncode,2);self.assertFalse(json.loads(b.stdout)['ok'])
if __name__=='__main__':unittest.main()
