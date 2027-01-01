import importlib.util,shutil,subprocess,tempfile,unittest
from pathlib import Path
p=Path(__file__).resolve().parents[1]/'skills/local-video-frame-accurate-shot-replace/scripts/replace.py'
s=importlib.util.spec_from_file_location('shotreplace',p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
class TestReplace(unittest.TestCase):
    def test_relative(self):
        for n in ('../a','/a','hidden/../a','.a','a//b','x;bad'):
            self.assertFalse(m.relative(n))
        self.assertTrue(m.relative('approved/x.mp4'))
    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'local ffmpeg')
    def test_actual(self):
        with tempfile.TemporaryDirectory(dir='.') as d:
            p=Path(d);a=p/'source.mp4';b=p/'shot.mp4';o=p/'out.mp4'
            def create(path,color,duration,audio):
                args=['ffmpeg','-v','error','-f','lavfi','-i',f'color=c={color}:s=64x64:r=8:d={duration}']
                if audio:args+=['-f','lavfi','-i',f'sine=frequency=250:sample_rate=16000:duration={duration}','-c:a','aac','-shortest']
                subprocess.run(args+['-c:v','libx264','-pix_fmt','yuv420p','-vf','setsar=1',str(path)],check=True)
            create(a,'red',2,True);create(b,'blue',1,False)
            data=a.read_bytes()
            r=m.replace(p.name,a.name,b.name,4,12,o.name);self.assertEqual(r['status'],'technical_candidate');self.assertTrue(r['audio_samples_equal']);self.assertEqual(r['output_frames'],16);self.assertEqual(data,a.read_bytes())
            with self.assertRaises(FileExistsError):m.replace(p.name,a.name,b.name,4,12,o.name)
            with self.assertRaises(ValueError):m.replace(p.name,a.name,b.name,4,11,'invalid.mp4')
            self.assertFalse((p/'invalid.mp4').exists())
if __name__=='__main__':unittest.main()
