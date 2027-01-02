import json
import subprocess
import sys
import unittest
import review as r

def row(i,t,hand=(10,10),obj=(13,14),visibility='visible'):
    return {'index':i,'time_ms':t,'visibility':visibility,'hand_point':list(hand) if hand is not None else None,'object_point':list(obj) if obj is not None else None}

def doc(rows,**kw):
    d={'width':200,'height':200,'required_span_ms':[0,1000],'max_gap_px':5,'max_sample_gap_ms':500,'frames':rows}
    d.update(kw)
    return json.dumps(d).encode()

class Tests(unittest.TestCase):
    def test_exact_inclusive_tolerance_and_sample_span(self):
        d=r.review(doc([row(0,0),row(5,500),row(10,1000)]))
        self.assertEqual(d['status'],'SAMPLED_PROXIMITY_WITHIN_TOLERANCE')
        self.assertEqual(d['longest_qualifying_sample_span_ms'],1000)
        self.assertEqual(d['frames'][0]['gap_px'],5)
        self.assertFalse(d['visual_approval'])

    def test_observed_gap_breaks_run(self):
        d=r.review(doc([row(0,0),row(5,500,obj=(20,10)),row(10,1000)]))
        self.assertEqual(d['status'],'REVIEW_PROJECTED_GAP')
        self.assertEqual(d['longest_qualifying_sample_span_ms'],0)
        self.assertEqual(d['out_of_tolerance_samples'],1)

    def test_occlusion_breaks_and_unknown(self):
        d=r.review(doc([row(0,0),row(5,500,None,None,'occluded'),row(10,1000)]))
        self.assertEqual(d['status'],'UNKNOWN')
        self.assertEqual(d['longest_qualifying_sample_span_ms'],0)
        self.assertFalse(d['sampled_coverage_complete'])

    def test_large_sample_gap_unknown(self):
        d=r.review(doc([row(0,0),row(10,1000)]))
        self.assertEqual(d['status'],'UNKNOWN')
        self.assertEqual(d['excessive_sample_intervals'],1)

    def test_missing_boundary_unknown(self):
        self.assertTrue(r.review(doc([row(1,100),row(6,600),row(10,1000)]))['missing_boundary'])

    def test_outside_and_incomplete(self):
        d=r.review(doc([row(0,0,obj=(20,10)),row(10,1000)]))
        self.assertEqual(d['status'],'REVIEW_PROJECTED_GAP')
        self.assertFalse(d['sampled_coverage_complete'])

    def test_invalid_coordinates_visibility_and_order(self):
        for rows in ([row(0,0,hand=(201,10)),row(10,1000)],[row(0,0,visibility='uncertain'),row(10,1000)],[row(0,0),row(0,1000)],[row(0,0,None,None),row(10,1000)]):
            with self.assertRaises(ValueError):
                r.review(doc(rows))

    def test_zero_gap(self):
        d=r.review(doc([row(0,0,obj=(10,10)),row(5,500,obj=(10,10)),row(10,1000,obj=(10,10))],max_gap_px=0))
        self.assertEqual(d['status'],'SAMPLED_PROXIMITY_WITHIN_TOLERANCE')

    def test_cli_unknown(self):
        d=subprocess.run([sys.executable,'-B',r.__file__],input=doc([row(0,0),row(10,1000)]),capture_output=True)
        self.assertEqual(d.returncode,1)
        self.assertEqual(json.loads(d.stdout)['status'],'UNKNOWN')

    def test_duplicate_key(self):
        with self.assertRaises(ValueError):
            r.review(doc([row(0,0),row(10,1000)]).replace(b'"width": 200',b'"width": 200, "width": 100'))

    def test_reversed_and_outside_span(self):
        for span in ([1000,0],[1,1000]):
            with self.assertRaises(ValueError):
                r.review(doc([row(0,0),row(10,1000)],required_span_ms=span))

if __name__=='__main__':
    unittest.main()
