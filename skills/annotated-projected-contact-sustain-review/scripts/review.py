import json
import math
import sys

LIMIT=262144

def unique(pairs):
    d={}
    for k,v in pairs:
        if k in d:
            raise ValueError('duplicate key')
        d[k]=v
    return d

def integer(v,lo,hi):
    if type(v) is not int or not lo<=v<=hi:
        raise ValueError('integer')
    return v

def point(v,w,h):
    if type(v) is not list or len(v)!=2:
        raise ValueError('point')
    return integer(v[0],0,w-1),integer(v[1],0,h-1)

def review(raw):
    if not 0<len(raw)<=LIMIT:
        raise ValueError('size')
    d=json.loads(raw.decode('utf-8'),object_pairs_hook=unique)
    if type(d) is not dict or set(d)!={'width','height','required_span_ms','max_gap_px','max_sample_gap_ms','frames'}:
        raise ValueError('fields')
    w,h=integer(d['width'],2,8192),integer(d['height'],2,8192)
    span=d['required_span_ms']
    if type(span) is not list or len(span)!=2:
        raise ValueError('span')
    start,end=[integer(n,0,10**9) for n in span]
    if start>=end:
        raise ValueError('empty/reversed span')
    threshold=integer(d['max_gap_px'],0,8192)
    max_time=integer(d['max_sample_gap_ms'],1,10000)
    frames=d['frames']
    if type(frames) is not list or not 2<=len(frames)<=240:
        raise ValueError('frame count')
    old_i=old_t=-1
    out=[]
    run_start=None
    longest=large_gaps=uncertain=outside=0
    for row in frames:
        if type(row) is not dict or set(row)!={'index','time_ms','visibility','hand_point','object_point'}:
            raise ValueError('frame fields')
        i,t=integer(row['index'],0,10**8),integer(row['time_ms'],start,end)
        if i<=old_i or t<=old_t:
            raise ValueError('frame/time order')
        gap=old_t>=0 and t-old_t>max_time
        if gap:
            large_gaps+=1
            run_start=None
        old_i,old_t=i,t
        v=row['visibility']
        hp,op=row['hand_point'],row['object_point']
        if v not in ('visible','occluded','uncertain'):
            raise ValueError('visibility')
        if v!='visible':
            if hp is not None or op is not None:
                raise ValueError('nonvisible points must be null')
            uncertain+=1
            run_start=None
            out.append({'index':i,'time_ms':t,'status':'UNKNOWN','reason':v,'gap_px':None})
            continue
        a,b=point(hp,w,h),point(op,w,h)
        gap2=(a[0]-b[0])**2+(a[1]-b[1])**2
        if gap2<=threshold**2:
            status='PROJECTED_GAP_WITHIN_TOLERANCE'
            if run_start is None:
                run_start=t
            longest=max(longest,t-run_start)
        else:
            status='PROJECTED_GAP_OUTSIDE_TOLERANCE'
            outside+=1
            run_start=None
        out.append({'index':i,'time_ms':t,'status':status,'gap_px':math.sqrt(gap2)})
    missing_boundary=out[0]['time_ms']!=start or out[-1]['time_ms']!=end
    complete=not (missing_boundary or large_gaps or uncertain)
    overall='REVIEW_PROJECTED_GAP' if outside else 'UNKNOWN' if not complete else 'SAMPLED_PROXIMITY_WITHIN_TOLERANCE'
    return {'status':overall,'sampled_coverage_complete':complete,'missing_boundary':missing_boundary,'excessive_sample_intervals':large_gaps,'unknown_samples':uncertain,'out_of_tolerance_samples':outside,'longest_qualifying_sample_span_ms':longest,'frames':out,'visual_approval':False}

def main():
    try:
        out=review(sys.stdin.buffer.read(LIMIT+1))
    except (ValueError,TypeError,RecursionError,UnicodeError,OverflowError):
        print('{"status":"INVALID_INPUT","visual_approval":false}')
        return 2
    print(json.dumps(out))
    return 1 if out['status']=='UNKNOWN' else 0

if __name__=='__main__':
    sys.exit(main())
