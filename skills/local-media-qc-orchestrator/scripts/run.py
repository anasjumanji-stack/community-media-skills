"""Fixed offline local media QC orchestration; no writes or publishing."""
import json, math, os, re, stat, subprocess, sys, time
from pathlib import Path
MAX_INPUT=32*1024
MAX_REPORT=1024*1024
KEYS={"root","video","width","height","fps","display_ratio","min_seconds","max_seconds","max_onset",
      "cadence_tolerance_ms","aspect_tolerance_percent","min_lufs","max_lufs","max_true_peak",
      "min_overlap_percent","max_start_delta_ms","max_end_delta_ms","max_discontinuity_ms","sample_times",
      "analysis_long_edge","min_laplacian_variance","border_threshold","border_fraction","border_extent"}

def unique(pairs):
    d={}
    for k,v in pairs:
        if k in d: raise ValueError("duplicate")
        d[k]=v
    return d
def number(v,lo,hi):
    if type(v) not in (int,float) or not lo<=v<=hi or not math.isfinite(v):raise ValueError("bounded number")
    return v
def integer(v,lo,hi):
    if type(v) is not int or not lo<=v<=hi:raise ValueError("bounded integer")
    return v
def path(value):
    if type(value) is not str or len(value)>240 or not re.fullmatch(r"[A-Za-z0-9_./-]+",value) or value.startswith("/"):
        raise ValueError("relative path")
    if any(not p or p.startswith(".") or ".." in p for p in value.split("/")):
        raise ValueError("hidden or traversal path")
    return value
def decimal(value,lo,hi):
    if type(value) is not str or not re.fullmatch(r"-?\d{1,4}(?:\.\d{1,6})?",value):raise ValueError("numeric string")
    number(float(value),lo,hi);return value
def positive_ratio(value,delimiter):
    if type(value) is not str or not re.fullmatch(r"[0-9]{1,6}(?:"+re.escape(delimiter)+r"[0-9]{1,6})?",value):raise ValueError("ratio")
    fields=value.split(delimiter)
    if any(not int(x) for x in fields):raise ValueError("ratio")
    return value
def validate(d):
    if type(d) is not dict or set(d)!=KEYS:raise ValueError("profile schema")
    path(d["root"]);video=path(d["video"])
    if not video.lower().endswith(".mp4"):raise ValueError("MP4 only")
    integer(d["width"],64,4096);integer(d["height"],64,4096)
    positive_ratio(d["fps"],"/");positive_ratio(d["display_ratio"],":")
    if ":" not in d["display_ratio"]:raise ValueError("display ratio")
    a=number(d["min_seconds"],.1,600); b=number(d["max_seconds"],a,600)
    number(d["max_onset"],0,30)
    for k,lo,hi in [('cadence_tolerance_ms',0,1000),('aspect_tolerance_percent',0,100),('min_lufs',-70,0),('max_lufs',-70,0),('max_true_peak',-60,6),('min_overlap_percent',0,100),('max_start_delta_ms',0,10000),('max_end_delta_ms',0,10000),('max_discontinuity_ms',0,1000)]:
        decimal(d[k],lo,hi)
    if float(d["min_lufs"])>float(d["max_lufs"]):raise ValueError("loudness range")
    samples=d["sample_times"]
    if type(samples) is not list or not 1<=len(samples)<=10:raise ValueError("sample count")
    for v in samples:number(v,0,b)
    if any(y<=x for x,y in zip(samples,samples[1:])) or samples[-1]>=b:raise ValueError("sample order")
    integer(d["analysis_long_edge"],128,1024);number(d["min_laplacian_variance"],0,16)
    integer(d["border_threshold"],0,64);number(d["border_fraction"],.8,1);number(d["border_extent"],.01,.25)
    return d
def verify_paths(d):
    # Refuse all symlink components and nonregular input before launching sibling readers.
    root=Path.cwd()
    for part in Path(d["root"]).parts:
        root=root/part
        st=root.lstat()
        if not stat.S_ISDIR(st.st_mode) or stat.S_ISLNK(st.st_mode):raise ValueError("root")
    leaf=root
    parts=Path(d["video"]).parts
    for i,part in enumerate(parts):
        leaf=leaf/part;st=leaf.lstat()
        if stat.S_ISLNK(st.st_mode) or (not stat.S_ISDIR(st.st_mode) if i<len(parts)-1 else not stat.S_ISREG(st.st_mode)):
            raise ValueError("input path")
    return str(leaf)
def plan(d):
    common=["--root",d["root"],"--video",d["video"]]
    samples=["--times",*[str(v) for v in d["sample_times"]]]
    fps=d["fps"]
    # Preflight min-fps accepts a floating number; observed cadence still uses exact rational.
    f=fps.split("/"); rate=int(f[0])/(int(f[1]) if len(f)>1 else 1)
    if not 1<=rate<=240:raise ValueError("frame rate")
    return [
        ("preflight","local-video-preflight/scripts/preflight.py",[str(Path(d["root"])/d["video"]),"--width",str(d["width"]),"--height",str(d["height"]),"--min-fps",str(rate-.01),"--max-onset",str(d["max_onset"]),"--min-seconds",str(d["min_seconds"]),"--max-seconds",str(d["max_seconds"])]),
        ("cadence","video-frame-cadence-review/scripts/review.py",common+["--expected-fps",fps,"--tolerance-ms",d["cadence_tolerance_ms"]]),
        ("aspect","local-media-aspect-ratio-review/scripts/review.py",common+["--expected-ratio",d["display_ratio"],"--tolerance-percent",d["aspect_tolerance_percent"]]),
        ("loudness","local-video-loudness-screen/scripts/review.py",common+["--min-integrated-lufs",d["min_lufs"],"--max-integrated-lufs",d["max_lufs"],"--max-true-peak-dbtp",d["max_true_peak"]]),
        ("stream_alignment","local-av-stream-alignment-review/scripts/review.py",common+["--min-overlap-percent",d["min_overlap_percent"],"--max-start-delta-ms",d["max_start_delta_ms"],"--max-end-delta-ms",d["max_end_delta_ms"],"--max-discontinuity-ms",d["max_discontinuity_ms"]]),
        ("sharpness","local-frame-sharpness-review/scripts/review.py",common+samples+["--analysis-long-edge",str(d["analysis_long_edge"]),"--min-laplacian-variance",str(d["min_laplacian_variance"])]),
        ("border","local-frame-border-screen/scripts/review.py",common+samples+["--threshold",str(d["border_threshold"]),"--dark-fraction",str(d["border_fraction"]),"--max-strip-fraction",str(d["border_extent"])])
    ]
def run(d):
    validate(d);verify_paths(d)
    jobs=plan(d);base=Path(__file__).resolve().parents[2]
    deadline=time.monotonic()+600; results=[]
    for name,relative,args in jobs:
        remaining=deadline-time.monotonic()
        if remaining<=0:
            results.append({"check":name,"status":"unavailable","reason":"total_timeout"});continue
        script=base/relative
        if not script.is_file() or script.is_symlink():
            results.append({"check":name,"status":"unavailable","reason":"sibling_missing"});continue
        try:
            result=subprocess.run([sys.executable,"-B",str(script),*args],stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=min(130,remaining),check=False)
            if len(result.stdout)>MAX_REPORT:raise ValueError("report size")
            report=json.loads(result.stdout.decode("utf-8"))
            if type(report) is not dict:raise ValueError("report format")
            results.append({"check":name,"status":"complete" if result.returncode==0 else "review",
                "exit_code":result.returncode,"report":report})
        except (OSError,ValueError,UnicodeError,subprocess.TimeoutExpired,RecursionError):
            results.append({"check":name,"status":"unavailable","reason":"child_report_or_runtime_failure"})
    clear=all(x["status"]=="complete" for x in results)
    return {"status":"technical_suite_complete" if clear else "review","checks":results,
            "visual_quality_verified":False,"rights_verified":False,"publication_authorized":False}
def parse(raw):
    if not 1<=len(raw)<=MAX_INPUT:raise ValueError("input size")
    return validate(json.loads(raw.decode("utf-8"),object_pairs_hook=unique,parse_constant=lambda _: (_ for _ in ()).throw(ValueError("constant"))))
def main():
    try: result=run(parse(sys.stdin.buffer.read(MAX_INPUT+1)))
    except (ValueError,OSError,TypeError,RecursionError,UnicodeError,OverflowError):
        print(json.dumps({"status":"invalid_profile"}));return 2
    print(json.dumps(result,indent=2,allow_nan=False))
    return 0 if result["status"]=="technical_suite_complete" else 1
if __name__=="__main__":sys.exit(main())
