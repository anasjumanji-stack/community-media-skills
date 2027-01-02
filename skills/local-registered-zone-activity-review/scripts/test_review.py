import json
import pathlib
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from PIL import Image
import review as r

def manifest(**changes):
    d={'target_rect':[1,1,3,3],'control_rect':[5,1,7,3],'rgb_delta':20,'target_min_fraction':.5,'control_max_fraction':.1,'max_gap_ms':1000,'frames':[{'index':i,'time_ms':i*500,'image':f'f{i}.png','offset':[0,0]} for i in range(3)]}
    d.update(changes)
    return json.dumps(d).encode()

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=pathlib.Path(self.tmp.name)
        for i in range(3):
            self.make(i)

    def tearDown(self):
        self.tmp.cleanup()

    def make(self,i,target=(0,0,0),control=(0,0,0),dx=0):
        im=Image.new('RGB',(10,5),(0,0,0))
        im.paste(target,(1+dx,1,3+dx,3))
        im.paste(control,(5+dx,1,7+dx,3))
        im.save(self.root/f'f{i}.png')

    def test_actual_target_activity(self):
        self.make(1,(255,0,0))
        d=r.review(self.root,manifest())
        self.assertEqual([v['status'] for v in d['intervals']],['TARGET_ACTIVITY_WITH_STABLE_CONTROL']*2)
        self.assertEqual(d['intervals'][0]['target_changed_fraction'],1)
        self.assertFalse(d['visual_approval'])

    def test_static_target(self):
        self.assertEqual(r.review(self.root,manifest())['intervals'][0]['status'],'TARGET_LOW_ACTIVITY')

    def test_global_change_control_unstable(self):
        self.make(1,(255,0,0),(255,0,0))
        self.assertEqual(r.review(self.root,manifest())['intervals'][0]['status'],'CONTROL_UNSTABLE')

    def test_registered_translation(self):
        for i in range(3):
            self.make(i,(255,0,0),(0,255,0),i)
        d=json.loads(manifest())
        for i,row in enumerate(d['frames']):
            row['offset']=[i,0]
        out=r.review(self.root,json.dumps(d).encode())
        self.assertEqual([v['status'] for v in out['intervals']],['TARGET_LOW_ACTIVITY']*2)

    def test_unknown_missing_and_gap(self):
        d=json.loads(manifest())
        d['frames'][1]['image']=d['frames'][1]['offset']=None
        self.assertEqual(r.review(self.root,json.dumps(d).encode())['status'],'UNKNOWN')
        self.assertEqual(r.review(self.root,manifest(max_gap_ms=100))['status'],'UNKNOWN')

    def test_overlap_and_bounds(self):
        for bad in (manifest(control_rect=[2,1,4,3]),manifest(control_rect=[50,1,52,3])):
            with self.assertRaises(ValueError):
                r.review(self.root,bad)

    def test_bad_mode(self):
        Image.new('RGBA',(10,5)).save(self.root/'f1.png')
        with self.assertRaises(ValueError):
            r.review(self.root,manifest())

    def test_symlink(self):
        (self.root/'linked.png').symlink_to(self.root/'f1.png')
        d=json.loads(manifest())
        d['frames'][1]['image']='linked.png'
        with self.assertRaises(OSError):
            r.review(self.root,json.dumps(d).encode())

    def test_cli(self):
        d=subprocess.run([sys.executable,'-B',r.__file__,'--root',str(self.root)],input=manifest(),capture_output=True)
        self.assertEqual(d.returncode,0)
        self.assertEqual(json.loads(d.stdout)['status'],'MEASURED_INTERVALS')

    def test_reject_hidden_png_metadata(self):
        p=self.root/'f1.png'; raw=p.read_bytes()
        for k,payload in ((b'acTL',struct.pack('>II',1,0)),(b'iCCP',b'invalid'),(b'gAMA',b'bad'),(b'cICP',b'\x01\x0d\x00\x01')):
            chunk=struct.pack('>I',len(payload))+k+payload+struct.pack('>I',zlib.crc32(k+payload)&0xffffffff)
            p.write_bytes(raw[:33]+chunk+raw[33:])
            with self.subTest(k=k),self.assertRaises(ValueError):
                r.review(self.root,manifest())

    def test_missing_baseline_and_nonzero_known_offset(self):
        d=json.loads(manifest())
        d['frames'][0]['image']=d['frames'][0]['offset']=None
        self.assertEqual(r.review(self.root,json.dumps(d).encode())['status'],'UNKNOWN')
        d=json.loads(manifest())
        d['frames'][0]['offset']=[1,0]
        d['frames'][1]['image']=d['frames'][1]['offset']=None
        with self.assertRaises(ValueError):
            r.review(self.root,json.dumps(d).encode())

    def test_duplicate_manifest_key(self):
        with self.assertRaises(ValueError):
            r.review(self.root,manifest().replace(b'"rgb_delta": 20',b'"rgb_delta": 20, "rgb_delta": 21'))

if __name__=='__main__':
    unittest.main()
