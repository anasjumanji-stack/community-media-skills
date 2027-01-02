import json
import sys
from fractions import Fraction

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

def cross(a,b,c):
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])

def area2(poly,w,h):
    if poly is None:
        return None
    if type(poly) is not list or not 3<=len(poly)<=32:
        raise ValueError('polygon vertex count')
    vertices=[]
    for p in poly:
        if type(p) is not list or len(p)!=2:
            raise ValueError('point')
        vertices.append((integer(p[0],0,w-1),integer(p[1],0,h-1)))
    if len(set(vertices))!=len(vertices):
        raise ValueError('duplicate vertex')
    n=len(vertices)
    sign=None
    for i,a in enumerate(vertices):
        j=(i+1)%n
        b=vertices[j]
        for k,c in enumerate(vertices):
            if k in (i,j):
                continue
            turn=cross(a,b,c)
            if turn==0:
                raise ValueError('collinear vertices')
            direction=turn>0
            if sign is None:
                sign=direction
            elif direction!=sign:
                raise ValueError('nonconvex or self-intersecting polygon')
    return abs(sum(a[0]*vertices[(i+1)%n][1]-a[1]*vertices[(i+1)%n][0] for i,a in enumerate(vertices)))

def ratio_info(r):
    return {'numerator':r.numerator,'denominator':r.denominator,'decimal':float(r)}

def unknown(i,reason):
    return {'status':'UNKNOWN','frame_index':i,'reason':reason,'visual_approval':False}

def review(raw):
    if not 0<len(raw)<=LIMIT:
        raise ValueError('input size')
    d=json.loads(raw.decode('utf-8'),object_pairs_hook=unique)
    if type(d) is not dict or set(d)!={'width','height','min_area_px2','control_drift_bp','prop_drift_bp','frames'}:
        raise ValueError('fields')
    w,h=integer(d['width'],2,8192),integer(d['height'],2,8192)
    minimum=integer(d['min_area_px2'],1,4096)*2
    control_limit=Fraction(integer(d['control_drift_bp'],0,5000),10000)
    prop_limit=Fraction(integer(d['prop_drift_bp'],0,10000),10000)
    rows=d['frames']
    if type(rows) is not list or not 2<=len(rows)<=120:
        raise ValueError('frame count')
    old_i=old_t=-1
    parsed=[]
    for row in rows:
        if type(row) is not dict or set(row)!={'index','time_ms','prop','control'}:
            raise ValueError('frame fields')
        i,t=integer(row['index'],0,10**8),integer(row['time_ms'],0,10**9)
        if i<=old_i or t<=old_t:
            raise ValueError('frame/time order')
        old_i,old_t=i,t
        parsed.append((i,t,area2(row['prop'],w,h),area2(row['control'],w,h)))
    for i,t,a,b in parsed:
        if a is None or b is None:
            return unknown(i,'missing_outline')
        if min(a,b)<minimum:
            return unknown(i,'outline_area_below_minimum')
    a0,b0=parsed[0][2:]
    out=[]
    for i,t,a,b in parsed:
        control=Fraction(b,b0)
        if abs(control-1)>control_limit:
            return unknown(i,'control_area_unstable')
        relative=Fraction(a*b0,b*a0)
        out.append({'index':i,'time_ms':t,'prop_area_twice_px2':a,'control_area_twice_px2':b,'control_area_ratio':ratio_info(control),'relative_prop_area_ratio':ratio_info(relative),'drift_flag':abs(relative-1)>prop_limit})
    return {'status':'REVIEW_AREA_DRIFT' if any(x['drift_flag'] for x in out) else 'MEASURED_WITHIN_TOLERANCE','frames':out,'visual_approval':False}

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
