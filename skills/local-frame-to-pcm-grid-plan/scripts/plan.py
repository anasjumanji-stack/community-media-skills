"""Bounded rational video-frame to PCM sample-frame grid planning."""
import json,sys,math
from fractions import Fraction
MAX_JSON=65536
def unique(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError("duplicate JSON key")
        d[k]=v
    return d
def integer(v,a,b):
    if type(v) is not int or not a<=v<=b:raise ValueError("integer outside bounds")
    return v
def rational(x):
    return {'num':x.numerator,'den':x.denominator}
def nearest_up(x):
    # Input is nonnegative. Compare integer numerator remainder, not binary floating point.
    q,r=divmod(x.numerator,x.denominator)
    return q+(2*r>=x.denominator)
def plan(raw):
    if not 0<len(raw)<=MAX_JSON:raise ValueError("manifest size")
    d=json.loads(raw.decode('utf-8'),object_pairs_hook=unique)
    if type(d) is not dict or set(d)!={'fps_num','fps_den','sample_rate','boundaries'}:raise ValueError("manifest fields")
    numerator=integer(d['fps_num'],1,100000);denominator=integer(d['fps_den'],1,100000)
    fps=Fraction(numerator,denominator)
    if not 1<=fps<=240:raise ValueError("frame rate bounds")
    rate=integer(d['sample_rate'],8000,192000)
    b=d['boundaries']
    if type(b) is not list or not 2<=len(b)<=1001:raise ValueError("boundary count")
    b=[integer(v,0,240*7200) for v in b]
    if b[0]!=0 or any(x>=y for x,y in zip(b,b[1:])):raise ValueError("ordered boundaries starting at zero required")
    seconds=Fraction(b[-1],1)/fps
    if seconds>7200:raise ValueError("duration bounds")
    exact=[Fraction(v*rate,1)/fps for v in b]
    grid=[nearest_up(v) for v in exact]
    errors=[Fraction(n)-x for n,x in zip(grid,exact)]
    mx=max(abs(e) for e in errors)
    slots=[{'video_start_frame':a,'video_end_frame':b,'pcm_start_frame':s,'pcm_end_frame':e,'pcm_frames':e-s} for a,b,s,e in zip(b,b[1:],grid,grid[1:])]
    if not (mx<=Fraction(1,2) and sum(x['pcm_frames'] for x in slots)==grid[-1] and all(x['pcm_frames']>0 for x in slots)):raise ValueError("grid invariant")
    return {'ok':True,'fps':rational(fps),'sample_rate':rate,'video_total_frames':b[-1],
            'duration_seconds':rational(seconds),'pcm_total_frames':grid[-1],
            'boundary_rule':'nearest integer sample frame, ties upward',
            'boundaries':[{'video_frame':v,'ideal_pcm_frame':rational(x),'pcm_frame':n,'signed_error_samples':rational(e)} for v,x,n,e in zip(b,exact,grid,errors)],
            'slots':slots,'maximum_absolute_boundary_error_samples':rational(mx),
            'media_verified':False,'scope':'declared constant-rate planning only'}
def main():
    try:r=plan(sys.stdin.buffer.read(MAX_JSON+1))
    except (ValueError,UnicodeError,OverflowError,TypeError,RecursionError):
        print(json.dumps({'ok':False,'reason':'invalid_frame_grid_declaration'}));return 2
    print(json.dumps(r,indent=2,allow_nan=False));return 0
if __name__=='__main__':sys.exit(main())
