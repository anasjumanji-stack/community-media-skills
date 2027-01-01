import math
import sys
sys.dont_write_bytecode = True
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import rain_study as r

class MathTests(unittest.TestCase):
    def test_drop_contact_and_no_crossing(self):
        c=r.validate_settings()
        for d in c["drops"]:
            t=d[3]
            poses=[r.drop_pose(d,f,c) for f in range(1,c["frames"]+1)]
            self.assertTrue(all(p["bottom"]>=0 for p in poses))
            self.assertAlmostEqual(poses[t-1]["bottom"],0)
            self.assertTrue(poses[t-1]["impact"])
            self.assertTrue(all(p["visible"] for p in poses[:t]))
            self.assertTrue(all(not p["visible"] for p in poses[t:]))
            self.assertGreater(poses[0]["location"][2],poses[t-1]["location"][2])
            self.assertEqual(poses,[r.drop_pose(d,f,c) for f in range(1,c["frames"]+1)])
    def test_ripple_timing_and_expansion(self):
        c=r.validate_settings()
        for d in c["drops"]:
            t=d[3];life=c["ripple_life"]
            self.assertFalse(r.ripple_pose(d,t-1,c)["visible"])
            self.assertTrue(r.ripple_pose(d,t,c)["visible"])
            self.assertGreater(r.ripple_pose(d,t+life-1,c)["scale"][0],r.ripple_pose(d,t,c)["scale"][0])
            self.assertFalse(r.ripple_pose(d,t+life,c)["visible"])
    def test_splash_above_ground(self):
        c=r.validate_settings()
        for d in c["drops"]:
            for f in range(1,c["frames"]+1):
                for i in range(4):
                    p=r.splash_pose(d,f,c,i)
                    self.assertGreaterEqual(p["location"][2]-p["scale"][2],-1e-9)
                    self.assertEqual(p["visible"],d[3]<=f<d[3]+5)
    def test_invalid_values(self):
        for kw in [{"frames":37},{"fps":True},{"ripple_life":13},
                   {"drops":[]},{"drops":[(0,0,1,35,.04)]},
                   {"drops":[(float("nan"),0,1,9,.04)]},
                   {"drops":[(0,0,1,9,.04)]*2},
                   {"drops":[(1.0,0,1,9,.04)]},{"drops":[(0,0,1,9.2,.04)]},
                   {"drops":[(0,0,1,9,.2)]}]:
            with self.subTest(kw=kw),self.assertRaises(ValueError):r.validate_settings(**kw)

if __name__=="__main__":unittest.main()
