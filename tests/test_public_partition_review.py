import importlib.util,tempfile,unittest
from pathlib import Path
p=Path(__file__).resolve().parents[1]/'skills/public-release-partitioned-review/scripts/review.py'
s=importlib.util.spec_from_file_location('partition',p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
class TestPartition(unittest.TestCase):
    def check(self,root):
        files=[p for p in root.rglob('*') if p.is_file()]
        flags=[str(p.relative_to(root)) for p in files if 'blocked-marker' in p.read_text()]
        return {'ok':not flags,'files':len(files),'findings':flags}
    def test_complete_and_late_flag(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            for i in range(501):(p/f'{i:04}.txt').write_text('ordinary')
            r=m.review(p,250,self.check);self.assertEqual(r['covered_files'],501);self.assertTrue(r['ok']);self.assertEqual([x['files'] for x in r['batches']],[250,250,1])
            (p/'0500.txt').write_text('blocked-marker');self.assertFalse(m.review(p,250,self.check)['ok'])
    def test_hidden_symlink(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/'a.txt').write_text('test')
            (p/'b.txt').symlink_to('a.txt')
            with self.assertRaises(ValueError):m.manifest(p)
            (p/'b.txt').unlink();(p/'.hidden').write_text('ok')
            with self.assertRaises(ValueError):m.manifest(p)
    def test_scanner_incomplete(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/'a.txt').write_text('test')
            with self.assertRaises(ValueError):m.review(p,250,lambda root:{'ok':True,'files':0})
            with self.assertRaises(ValueError):m.review(p,501,self.check)
    def test_change_during_review(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);a=p/'a.txt';a.write_text('first')
            def check(r):
                a.write_text('second')
                return {'ok':True,'files':1}
            self.assertFalse(m.review(p,250,check)['ok'])
if __name__=='__main__':unittest.main()
