import importlib.util,shutil,subprocess,tempfile,unittest
from pathlib import Path
p=Path(__file__).resolve().parents[1]/'skills/local-h264-square-pixel-metadata-fix/scripts/fix.py'
s=importlib.util.spec_from_file_location('square',p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
class TestFix(unittest.TestCase):
    def test_path(self):
        for n in ('../x','/x','.x','x;cmd','x//y'):self.assertFalse(m.safe(n))
    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'local ffmpeg')
    def test_actual(self):
        with tempfile.TemporaryDirectory(dir='.') as d:
            p=Path(d);a=p/'source.mp4';b=p/'new.mp4'
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=c=red:s=64x96:r=8:d=1','-f','lavfi','-i','sine=frequency=200:sample_rate=16000:duration=1','-vf','setsar=2','-c:v','libx264','-pix_fmt','yuv420p','-c:a','aac','-shortest',str(a)],check=True)
            old=a.read_bytes()
            r=m.repair(p.name,a.name,b.name,64,96);self.assertTrue(r['decoded_samples_equal']);self.assertEqual(r['status'],'technical_candidate');self.assertEqual(r['after']['dar'],'2:3');self.assertEqual(a.read_bytes(),old)
            with self.assertRaises(FileExistsError):m.repair(p.name,a.name,b.name,64,96)
            with self.assertRaises(ValueError):m.repair(p.name,a.name,'wrong.mp4',64,94)
            self.assertFalse((p/'wrong.mp4').exists())
if __name__=='__main__':unittest.main()
