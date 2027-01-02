import hashlib
import json
import pathlib
import subprocess
import sys
import unittest
from generate import generate,validate


class FoliageTests(unittest.TestCase):
    def test_determinism(self):
        self.assertEqual(generate(7,194),generate(7,194))
    def test_seed_varies_geometry(self):
        self.assertNotEqual(generate(7,194)[0],generate(7,195)[0])
    def test_actual_counts(self):
        for n in (3,7,12):
            data,r=generate(n,0)
            self.assertEqual(r['vertices'],6*(n+2)+10*n)
            self.assertEqual(r['faces'],12*(n+1)+8+14*n)
            self.assertEqual(r['attachment_edges'],2*n)
            self.assertEqual(r['obj_sha256'],hashlib.sha256(data).hexdigest())
            self.assertEqual(validate(data,r['anchors'])['connected_components'],1)
    def test_reject_outside_ranges(self):
        for args in [(2,0),(13,0),(7,-1),(7,4294967296)]:
            with self.assertRaises(ValueError): generate(*args)
    def test_reject_floating_vertex(self):
        data,r=generate(3,1)
        with self.assertRaisesRegex(ValueError,'disconnected'):
            validate(data+b'v 9 9 9\n',r['anchors'])
    def test_reject_degenerate(self):
        data,r=generate(3,1)
        with self.assertRaises(ValueError): validate(data+b'f 1 1 2\n',r['anchors'])
    def test_reject_bad_attachment(self):
        data,r=generate(3,1)
        a=list(r['anchors']);a[0]=(1,20,a[0][2],a[0][3])
        with self.assertRaisesRegex(ValueError,'attachment edge'): validate(data,a)
    def test_cli_exact_receipt(self):
        r=subprocess.run([sys.executable,str(pathlib.Path(__file__).with_name('generate.py')),
                          '--branches','6','--seed','21'],capture_output=True,check=True)
        rec=json.loads(r.stderr)
        self.assertEqual(rec['obj_sha256'],hashlib.sha256(r.stdout).hexdigest())
        self.assertEqual(rec['branches'],6)
        self.assertEqual(validate(r.stdout,rec['anchors'])['faces'],rec['faces'])
    def test_invalid_index(self):
        data,r=generate(3,1)
        with self.assertRaisesRegex(ValueError,'invalid face'):
            validate(data+b'f 1 2 9900\n',r['anchors'])


if __name__=='__main__':
    unittest.main()
