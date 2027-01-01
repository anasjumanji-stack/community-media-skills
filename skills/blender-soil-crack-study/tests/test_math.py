import math
import sys
sys.dont_write_bytecode = True
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import soil_crack as s
class MathTests(unittest.TestCase):
    def test_reproducible_matching_seam(self):
        c=s.validate_settings()
        p=s.seam_points(c);self.assertEqual(p,s.seam_points(c))
        self.assertEqual(len(p),c["segments"]+1)
        self.assertTrue(all(a[1]<b[1] for a,b in zip(p,p[1:])))
        self.assertTrue(all(abs(v[0])<=c["jitter"] and v[2]==0 for v in p))
        l,lf,li=s.tile_mesh(c,-1);r,rf,ri=s.tile_mesh(c,1)
        self.assertEqual([l[i] for i in li],[r[i] for i in ri])
        self.assertEqual([l[i] for i in li],p)
        self.assertTrue(all(abs(x[0])<=c["half_width"] and -c["depth"]<=x[2]<=0 for x in l+r))
        self.assertTrue(all(0<=j<len(l) for f in lf for j in f))
        self.assertTrue(all(0<=j<len(r) for f in rf for j in f))
    def test_tile_topology_closed_edges(self):
        c=s.validate_settings()
        for side in [-1,1]:
            _,faces,_=s.tile_mesh(c,side);edges={}
            for face in faces:
                for a,b in zip(face,face[1:]+face[:1]):
                    k=tuple(sorted((a,b)));edges[k]=edges.get(k,0)+1
            self.assertTrue(all(n==2 for n in edges.values()))
    def test_bounded_monotonic_gap(self):
        c=s.validate_settings(gap=.23,frames=24)
        g=[s.gap_at(i,c) for i in range(1,25)]
        self.assertEqual(g[0],0);self.assertAlmostEqual(g[-1],.23)
        self.assertTrue(all(0<=x<=.23 for x in g))
        self.assertTrue(all(a<b for a,b in zip(g,g[1:])))
    def test_bad_bounds(self):
        for kw in [{"gap":.5},{"gap":float("nan")},{"segments":100},{"frames":True},{"fps":0},
                   {"jitter":.6},{"depth":0},{"length":4},{"half_width":.05},{"seed":-1}]:
            with self.subTest(kw=kw),self.assertRaises(ValueError):s.validate_settings(**kw)
        c=s.validate_settings()
        with self.assertRaises(ValueError):s.tile_mesh(c,0)
        with self.assertRaises(ValueError):s.gap_at(c["frames"]+1,c)
if __name__=="__main__":unittest.main()
