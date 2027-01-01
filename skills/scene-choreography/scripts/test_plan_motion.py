"""Synthetic timing tests for normal and invalid inputs."""
import math
import unittest
from plan_motion import build

class ChoreographyTest(unittest.TestCase):
    def test_endpoints(self):
        r=build(96,24)
        self.assertEqual(r["keys"][0]["progress"],0)
        self.assertEqual(r["keys"][-1]["progress"],1)
        self.assertEqual(r["duration_seconds"],4)
        self.assertEqual(len(r["keys"]),96)
    def test_monotonic_action(self):
        r=build(96,24)
        act=[k["progress"] for k in r["keys"] if k["phase"]=="act"]
        self.assertEqual(act,sorted(act))
        self.assertGreater(act[-1],1)
    def test_safe_bounds(self):
        self.assertRaises(ValueError,build,100000,24)
        self.assertRaises(ValueError,build,96,0)
        self.assertRaises(ValueError,build,96,24,.8)
        self.assertRaises(ValueError,build,96,24,.18,.8,math.nan)
    def test_zero_overshoot(self):
        r=build(96,24,overshoot=0)
        self.assertTrue(all(0<=k["progress"]<=1 for k in r["keys"]))

if __name__=="__main__":
    unittest.main()
