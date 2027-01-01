"""Exhaustive bounded partitioning for the unchanged public-release-check scanner."""
import argparse,hashlib,importlib.util,json,stat,sys,tempfile
from pathlib import Path
MAX_FILES=5000
MAX_TOTAL_BYTES=100*1024*1024
ALLOWED={'.md','.py','.json','.csv','.txt','.yaml','.yml','.toml'}
MAX_FILE_BYTES=200000
def manifest(root):
    if root.is_symlink() or not root.is_dir():raise ValueError('real staging root required')
    entries={};total=0
    for p in sorted(root.rglob('*')):
        rel=p.relative_to(root);label=rel.as_posix();info=p.lstat()
        if stat.S_ISLNK(info.st_mode):raise ValueError('symlink in staging')
        if label!='.gitignore' and any(x.startswith('.') or x=='__pycache__' for x in rel.parts):raise ValueError('hidden or cache entry')
        if stat.S_ISDIR(info.st_mode):continue
        if not stat.S_ISREG(info.st_mode) or (label!='.gitignore' and p.suffix.lower() not in ALLOWED):raise ValueError('unexpected file kind')
        if info.st_size>MAX_FILE_BYTES:raise ValueError('file too large')
        total+=info.st_size
        if total>MAX_TOTAL_BYTES or len(entries)>=MAX_FILES:raise ValueError('total review bounds')
        raw=p.read_bytes()
        if len(raw)!=info.st_size:raise ValueError('changed during manifest')
        entries[label]=(len(raw),hashlib.sha256(raw).hexdigest())
    if not entries:raise ValueError('empty staging')
    return entries
def load_guard():
    guard=Path(__file__).resolve().parents[2]/'public-release-check/scripts/github_public_guard.py'
    if not guard.is_file() or guard.is_symlink():raise ValueError('verified sibling scanner required')
    spec=importlib.util.spec_from_file_location('guard',guard)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module.inspect
def review(root,batch_size,inspect=None):
    if type(batch_size) is not int or not 1<=batch_size<=500:raise ValueError('batch size must not exceed scanner limit')
    before=manifest(root);names=sorted(before);covered=[];results=[];inspect=inspect or load_guard()
    for i in range(0,len(names),batch_size):
        current=names[i:i+batch_size]
        with tempfile.TemporaryDirectory(prefix='public-check-') as d:
            batch=Path(d)
            for label in current:
                data=(root/label).read_bytes();fingerprint=(len(data),hashlib.sha256(data).hexdigest())
                if fingerprint!=before[label]:raise ValueError('staged file changed')
                dst=batch/label;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(data)
            result=inspect(batch)
            if type(result) is not dict or result.get('files')!=len(current) or type(result.get('ok')) is not bool:
                raise ValueError('incomplete scanner result')
            results.append({'batch':i//batch_size+1,'files':len(current),'ok':result['ok'],'findings':result.get('findings',[])})
            covered.extend(current)
    stable=manifest(root)==before
    complete=len(covered)==len(set(covered))==len(names) and set(covered)==set(names)
    return {'ok':stable and complete and all(x['ok'] for x in results),'files':len(names),'covered_files':len(covered),'full_disjoint_coverage':complete,'unchanged_manifest':stable,'batches':results,'publication_authorized':False}
def main():
    parser=argparse.ArgumentParser();parser.add_argument('root',type=Path);parser.add_argument('--batch-size',type=int,default=250);args=parser.parse_args()
    try:r=review(args.root,args.batch_size)
    except (ValueError,OSError,TypeError,OverflowError,ImportError):r={'ok':False,'reason':'invalid_or_incomplete_partition_review','publication_authorized':False}
    print(json.dumps(r,indent=2,allow_nan=False));return 0 if r['ok'] else 1
if __name__=='__main__':sys.exit(main())
