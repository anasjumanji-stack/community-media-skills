import importlib.util,shutil,subprocess,tempfile,unittest
from pathlib import Path
from fractions import Fraction as F
p=Path(__file__).resolve().parents[1]/'skills/local-video-timeline-equivalence-review/scripts/review.py'
s=importlib.util.spec_from_file_location('timeline',p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
class TestTimeline(unittest.TestCase):
    def test_compare(self):
        a={'start':F(0),'span':F(2,3),'timeline':[(F(0),F(1,3)),(F(1,3),F(1,3))]}
        self.assertEqual(m.compare(a,a,0)['status'],'time_equivalent')
        b=dict(a,span=F(1,3),timeline=[(F(0),F(1,3)),(F(1,3),F(0))])
        self.assertEqual(set(m.compare(a,b,.1)['flags']),{'frame_duration_differs','stream_duration_differs'})
    def test_normalize(self):
        meta={'streams':[{'time_base':'1/1000','avg_frame_rate':'25/1','start_pts':0,'duration_ts':80}]}
        a=m.normalize(meta,[{'best_effort_timestamp':0,'pkt_duration':40},{'best_effort_timestamp':40,'pkt_duration':40}]);self.assertEqual(a['span'],F(2,25))
        with self.assertRaises(ValueError):m.normalize(meta,[{'best_effort_timestamp':40,'pkt_duration':1},{'best_effort_timestamp':40,'pkt_duration':1}])
        with self.assertRaises(ValueError):m.normalize(meta,[{'best_effort_timestamp':0}])
    def test_path(self):
        with tempfile.TemporaryDirectory(dir='.') as d:
            p=Path(d)
            (p/'a.mp4').write_bytes(b'x');(p/'s.mp4').symlink_to('a.mp4')
            with self.assertRaises((ValueError,OSError)):m.open_media(p.name,'s.mp4')
            with self.assertRaises((ValueError,OSError)):m.open_media(p.name,'../a.mp4')
    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'local FFmpeg')
    def test_actual(self):
        with tempfile.TemporaryDirectory(dir='.') as d:
            p=Path(d);a=p/'a.mp4';b=p/'b.mp4';c=p/'c.mp4'
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=s=64x64:r=8:d=1','-c:v','libx264',str(a)],check=True)
            subprocess.run(['ffmpeg','-v','error','-i',str(a),'-c','copy',str(b)],check=True)
            subprocess.run(['ffmpeg','-v','error','-i',str(a),'-t','0.5','-c:v','libx264',str(c)],check=True)
            x=m.read(p.name,'a.mp4');y=m.read(p.name,'b.mp4');z=m.read(p.name,'c.mp4')
            self.assertEqual(m.compare(x,y,0)['status'],'time_equivalent');self.assertIn('frame_count_differs',m.compare(x,z,0)['flags'])
if __name__=='__main__':unittest.main()
