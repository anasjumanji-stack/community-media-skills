import importlib.util
from pathlib import Path
import unittest
spec=importlib.util.spec_from_file_location("luma",Path(__file__).resolve().parents[1]/"skills/frame-luminance-jump-review/scripts/review.py")
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
def doc(times,vals,**kw):
    return {"duration_ms":times[-1],"max_sample_gap_ms":100,"jump_threshold":40,"reversal_window_ms":300,
            "samples":[{"time_ms":t,"mean_luma":v} for t,v in zip(times,vals)],**kw}
class ReviewTests(unittest.TestCase):
    def test_clear(self):
        x=m.review(doc([0,100,200],[20,35,40]));self.assertEqual(x["status"],"no_selected_flags");self.assertFalse(x["medical_or_flashing_safety_certified"])
    def test_threshold_equal(self):
        x=m.review(doc([0,100],[20,60]));self.assertEqual(x["counts"]["large_steps"],1)
    def test_reversal(self):
        x=m.review(doc([0,100,200,300],[20,100,20,100]));self.assertEqual(x["counts"]["opposite_large_steps"],2)
    def test_same_sign(self):
        self.assertEqual(m.review(doc([0,100,200],[10,70,130]))["counts"]["opposite_large_steps"],0)
    def test_reversal_window(self):
        x=m.review(doc([0,100,500],[20,100,20]));self.assertEqual(x["counts"]["opposite_large_steps"],0);self.assertEqual(x["counts"]["coverage_gaps"],1)
    def test_edges(self):
        x=m.review(doc([200,300],[20,25],duration_ms=500));self.assertEqual(x["counts"]["coverage_gaps"],2)
    def test_order(self):
        with self.assertRaises(ValueError):m.review(doc([0,100,100],[20,30,40]))
    def test_out_of_bounds(self):
        for v in (-1,256,True,float("nan"),float("inf")):
            with self.assertRaises(ValueError):m.review(doc([0,100],[20,v]))
    def test_outside_duration(self):
        with self.assertRaises(ValueError):m.review(doc([0,100],[0,0],duration_ms=90))
    def test_duplicate_raw(self):
        with self.assertRaises(ValueError):m.parse(b'{"duration_ms":100,"duration_ms":200}')
    def test_limit(self):
        x=m.review(doc(list(range(0,100100,100)),[0 if i%2==0 else 255 for i in range(1001)]))
        self.assertEqual(x["counts"]["large_steps"],1000);self.assertEqual(len(x["examples"]["large_steps"]),500)
    def test_exact_schema(self):
        with self.assertRaises(ValueError):m.review(doc([0,100],[0,0],extra=1))
if __name__=="__main__":unittest.main()
