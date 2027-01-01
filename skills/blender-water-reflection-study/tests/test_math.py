import sys,unittest
sys.dont_write_bytecode = True
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import water_reflection as w
class MathTests(unittest.TestCase):
    def test_defaults(self):
        c=w.validate_settings();self.assertEqual(c["smooth"],.055);self.assertEqual(c["rough"],.42)
        self.assertAlmostEqual(c["ior"],1.333);self.assertEqual(c["transmission"],.65)
    def test_difference_bound(self):
        self.assertEqual(w.validate_settings(smooth=.1,rough=.3)["rough"],.3)
        with self.assertRaises(ValueError):w.validate_settings(smooth=.24,rough=.3)
    def test_out_of_range(self):
        for kw in [{"smooth":0},{"rough":.9},{"ior":1.8},{"transmission":.9},{"smooth":True},
                   {"rough":float("nan")},{"ior":float("inf")},{"transmission":-.1}]:
            with self.subTest(kw=kw),self.assertRaises(ValueError):w.validate_settings(**kw)
    def test_result_is_independent(self):
        a=w.validate_settings();b=w.validate_settings();a["rough"]=.1
        self.assertEqual(b["rough"],.42)
if __name__=="__main__":unittest.main()
