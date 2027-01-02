import hashlib
import io
import json
import subprocess
import sys
import unittest
from PIL import Image
import generate as g

class Tests(unittest.TestCase):
    def test_periodic_positive_negative_coordinates(self):
        t=g.Tile(64,731)
        for x,y in ((0,0),(7,17),(-3,-9),(63,63),(120,-100)):
            self.assertEqual(t.pixel(x,y),t.pixel(x+64,y-64))

    def test_lattice_wrap_and_weight(self):
        grid=g.lattice(5,4)
        self.assertEqual(g.smooth(0),0)
        self.assertEqual(g.smooth(256),256)
        self.assertEqual(g.noise(grid,64,-1,7),g.noise(grid,64,63,7))

    def test_deterministic_and_seed_variation(self):
        a,ra=g.generate(64,7);b,rb=g.generate(64,7);c,rc=g.generate(64,8)
        self.assertEqual(a,b)
        self.assertEqual(ra['raw_rgb_sha256'],rb['raw_rgb_sha256'])
        self.assertNotEqual(ra['raw_rgb_sha256'],rc['raw_rgb_sha256'])

    def test_actual_dimensions_pixels_and_receipt(self):
        raw,d=g.generate(64,123)
        with Image.open(io.BytesIO(raw)) as im:
            self.assertEqual((im.mode,im.size),('RGB',(64,64)))
            self.assertEqual(d['raw_rgb_sha256'],hashlib.sha256(im.tobytes()).hexdigest())
            pixels=im.tobytes()
            self.assertGreater(len({pixels[i:i+3] for i in range(0,len(pixels),3)}),50)
        self.assertTrue(d['decoded_rgb_verified'])
        self.assertFalse(d['visual_approval'])

    def test_actual_adjacency(self):
        raw,d=g.generate(64,123)
        with Image.open(io.BytesIO(raw)) as im:
            expected=max(g.delta(im.getpixel((0,y)),im.getpixel((63,y))) for y in range(64))
        self.assertEqual(d['adjacency']['wrap_horizontal']['max_channel_step_max'],expected)
        self.assertEqual(d['adjacency']['interior_horizontal']['pairs'],64*63)

    def test_bounds(self):
        for size,seed in ((63,1),(64,-1),(64,2**32),(True,1),(64,True)):
            with self.assertRaises(ValueError):
                g.generate(size,seed)

    def test_cli(self):
        cmd=[sys.executable,'-B',g.__file__,'--size','64','--seed','5']
        ok=subprocess.run(cmd,capture_output=True)
        self.assertEqual(ok.returncode,0)
        self.assertTrue(json.loads(ok.stderr)['ok'])
        self.assertTrue(ok.stdout.startswith(b'\x89PNG'))
        cmd[cmd.index('64')]='65'
        bad=subprocess.run(cmd,capture_output=True)
        self.assertEqual((bad.returncode,bad.stdout),(2,b''))

    def test_output_hash(self):
        raw,d=g.generate(128,0)
        self.assertEqual(hashlib.sha256(raw).hexdigest(),d['png_sha256'])
        self.assertTrue(d['period_boundary_sample_match'])

if __name__=='__main__':
    unittest.main()
