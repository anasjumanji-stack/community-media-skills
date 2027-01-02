import json
import subprocess
import sys
import unittest
import review as r

def square(x,y,n):
    return [[x,y],[x+n,y],[x+n,y+n],[x,y+n]]
BASE=square(10,10,20)
CONTROL=square(60,10,20)

def row(i,t,p,c):
    return {'index':i,'time_ms':t,'prop':p,'control':c}

def doc(p,c=CONTROL,**kw):
    d={'width':200,'height':200,'min_area_px2':4,'control_drift_bp':1000,'prop_drift_bp':1000,'frames':[row(0,0,BASE,CONTROL),row(12,500,p,c)]}
    d.update(kw)
    return json.dumps(d).encode()

class Tests(unittest.TestCase):
    def test_translation_and_reversed_winding(self):
        out=r.review(doc(list(reversed(square(15,25,20)))))
        self.assertEqual(out['status'],'MEASURED_WITHIN_TOLERANCE')
        self.assertEqual(out['frames'][1]['relative_prop_area_ratio']['decimal'],1)
        self.assertFalse(out['visual_approval'])

    def test_shrinking_prop(self):
        out=r.review(doc(square(10,10,10)))
        self.assertEqual(out['status'],'REVIEW_AREA_DRIFT')
        self.assertEqual(out['frames'][1]['relative_prop_area_ratio']['denominator'],4)

    def test_uniform_scale_control_gate(self):
        out=r.review(doc(square(10,10,21),square(60,10,21),control_drift_bp=1100))
        self.assertEqual(out['frames'][1]['relative_prop_area_ratio']['decimal'],1)
        self.assertEqual(r.review(doc(square(10,10,30),square(60,10,30)))['reason'],'control_area_unstable')

    def test_missing_and_tiny(self):
        self.assertEqual(r.review(doc(None))['status'],'UNKNOWN')
        self.assertEqual(r.review(doc(square(10,10,1)))['reason'],'outline_area_below_minimum')

    def test_exact_threshold(self):
        p=[[10,10],[28,10],[28,30],[10,30]]
        out=r.review(doc(p))
        self.assertEqual(out['frames'][1]['relative_prop_area_ratio']['numerator'],9)
        self.assertEqual(out['frames'][1]['relative_prop_area_ratio']['denominator'],10)
        self.assertFalse(out['frames'][1]['drift_flag'])

    def test_invalid_polygons(self):
        for p in ([[0,0],[10,10],[10,0],[0,10]],[[0,0],[2,0],[4,0]],[[0,0],[2,0],[1,1],[2,2],[0,2]],[[0,0],[300,0],[0,10]],[[0,0],[2,0],[0,0]]):
            with self.assertRaises(ValueError):
                r.review(doc(p))

    def test_invalid_timing(self):
        d=json.loads(doc(BASE))
        d['frames'][1]['index']=0
        with self.assertRaises(ValueError):
            r.review(json.dumps(d).encode())

    def test_cli(self):
        d=subprocess.run([sys.executable,'-B',r.__file__],input=doc(None),capture_output=True)
        self.assertEqual(d.returncode,1)
        self.assertEqual(json.loads(d.stdout)['status'],'UNKNOWN')

    def test_duplicate_key(self):
        with self.assertRaises(ValueError):
            r.review(doc(BASE).replace(b'"width": 200',b'"width": 200, "width": 199'))

    def test_late_missing_not_ignored(self):
        d=json.loads(doc(square(10,10,10)))
        d['frames'].append(row(24,1000,None,CONTROL))
        self.assertEqual(r.review(json.dumps(d).encode())['reason'],'missing_outline')

if __name__=='__main__':
    unittest.main()
