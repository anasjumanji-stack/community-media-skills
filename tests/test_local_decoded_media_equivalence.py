import importlib.util, os, shutil, subprocess, tempfile, unittest
from pathlib import Path
path=Path(__file__).resolve().parents[1]/'skills/local-decoded-media-equivalence-review/scripts/review.py'
spec=importlib.util.spec_from_file_location('equiv',path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class Review(unittest.TestCase):
    def test_paths(self):
        with tempfile.TemporaryDirectory(dir='.') as d:
            root=Path(d);p=root/'ok.mp4';p.write_bytes(b'1')
            self.assertEqual(m.locate(root.name,'ok.mp4'),p.resolve())
            for x in ['../ok.mp4','/ok.mp4','./ok.mp4','-i;bad','', 'x.mov']:
                with self.assertRaises((ValueError,OSError)):m.locate(root.name,x)
            (root/'empty.mp4').touch()
            with self.assertRaises(ValueError):m.locate(root.name,'empty.mp4')
            (root/'sym.mp4').symlink_to('ok.mp4')
            with self.assertRaises(ValueError):m.locate(root.name,'sym.mp4')
    @unittest.skipUnless(os.name=='posix' and Path('/proc/self/fd').exists(),'local descriptor support')
    def test_descriptor_anchors_file(self):
        with tempfile.TemporaryDirectory(dir='.') as d:
            root=Path(d);p=root/'ok.mp4';p.write_bytes(b'original')
            fd,path,fingerprint=m.open_input(root.name,'ok.mp4')
            try:
                p.rename(root/'renamed.mp4');p.write_bytes(b'replacement')
                self.assertEqual(os.read(fd,64),b'original')
                self.assertEqual(Path(path).read_bytes(),b'original')
            finally:os.close(fd)
    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'local ffmpeg required')
    def test_actual_sample_identity_and_changes(self):
        with tempfile.TemporaryDirectory(dir='.') as d:
            root=Path(d);p=root/'a.mp4';q=root/'b.mp4';z=root/'c.mp4'
            def create(target,color):
                subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=c='+color+':s=64x64:r=8:d=1','-f','lavfi','-i','sine=frequency=500:sample_rate=16000:duration=1','-c:v','libx264','-pix_fmt','yuv420p','-c:a','aac','-shortest',str(target)],check=True)
            create(p,'red');subprocess.run(['ffmpeg','-v','error','-i',str(p),'-c','copy','-metadata','title=sample',str(q)],check=True)
            result=m.review(root.name,'a.mp4','b.mp4')
            self.assertEqual(result['status'],'samples_equal');self.assertFalse(result['timing_verified'])
            create(z,'blue');result=m.review(root.name,'a.mp4','c.mp4')
            self.assertEqual(result['status'],'review');self.assertFalse(result['video_samples_equal'])
if __name__=='__main__':unittest.main()
