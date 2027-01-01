import math
import sys
sys.dont_write_bytecode = True
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import ripple_study as r

class MathTests(unittest.TestCase):
    def test_bounds_and_topology(self):
        c=r.validate_settings()
        v,f=r.mesh_topology(c)
        self.assertEqual(len(v),1+c['rings']*c['segments'])
        self.assertEqual(len(f),c['rings']*c['segments'])
        self.assertTrue(all(0<=j<len(v) for face in f for j in face))
    def test_deterministic_displacement_bounded_and_fixed_shore(self):
        c=r.validate_settings(source=(.15,-.1))
        a=r.sample_displacement(c,1);b=r.sample_displacement(c,13)
        self.assertEqual(a,r.sample_displacement(c,1))
        self.assertGreater(max(abs(x-y) for x,y in zip(a,b)),.03)
        self.assertEqual(a[-c['segments']:],[0.0]*c['segments'])
        self.assertEqual(b[-c['segments']:],[0.0]*c['segments'])
        self.assertTrue(all(abs(x)<=c['amplitude']+1e-9 for x in a+b))
    def test_wave_packet_moves_radially(self):
        c=r.validate_settings()
        # At one second, the travelling packet is near speed*time.
        initial=r.height(0,0,0,c)
        later=r.height(c['speed'],0,1,c)
        self.assertAlmostEqual(initial,c['amplitude'])
        self.assertAlmostEqual(later,c['amplitude']*math.exp(-c['decay']))
        self.assertGreater(abs(later),abs(r.height(0,0,1,c)))
    def test_invalid_values(self):
        for bad in [{'radius':float('nan')},{'frames':True},{'segments':65},{'rings':11},
                    {'amplitude':.4},{'source':(.8,.8)},{'fps':0},{'speed':float('inf')},
                    {'wavelength':.2,'segments':24},{'rings':12,'radius':3}]:
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                r.validate_settings(**bad)
        with self.assertRaises(ValueError):r.sample_displacement(r.validate_settings(),0)

if __name__=="__main__":unittest.main()
