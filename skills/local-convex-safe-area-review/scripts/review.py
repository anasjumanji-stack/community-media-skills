#!/usr/bin/env python3
"""Bounded pure-Python convex-polygon layout diagnostics."""
import json
import math
import sys

MAX_BYTES = 262_144
EPS = 1e-8
AREA_EPS = 1e-5


def error(message):
    raise ValueError(message)


def exact_keys(obj, keys):
    if not isinstance(obj, dict) or set(obj) != set(keys):
        error("unexpected or missing object field")


def ident(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 96:
        error("invalid identifier")
    return value


def number(value, limit=65536.0):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        error("coordinate must be numeric")
    try:
        val = float(value)
    except (OverflowError, ValueError):
        error("coordinate out of range")
    if not math.isfinite(val) or abs(val) > limit:
        error("coordinate out of range")
    return val


def cross(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def signed_area(p):
    return 0.5 * math.fsum(a[0]*b[1]-a[1]*b[0] for a, b in zip(p, p[1:]+p[:1]))


def area(p):
    return abs(signed_area(p)) if len(p) >= 3 else 0.0


def on_segment(a, b, c):
    return abs(cross(a, b, c)) <= EPS and all(min(a[i], b[i])-EPS <= c[i] <= max(a[i], b[i])+EPS for i in range(2))


def intersects(a, b, c, d):
    s1, s2, s3, s4 = cross(a, b, c), cross(a, b, d), cross(c, d, a), cross(c, d, b)
    return ((s1 > EPS and s2 < -EPS or s1 < -EPS and s2 > EPS) and
            (s3 > EPS and s4 < -EPS or s3 < -EPS and s4 > EPS)) or any((on_segment(a,b,c),on_segment(a,b,d),on_segment(c,d,a),on_segment(c,d,b)))


def polygon(raw):
    if not isinstance(raw, list) or not 3 <= len(raw) <= 16:
        error("polygon requires 3–16 ordered vertices")
    p = []
    for item in raw:
        if not isinstance(item, list) or len(item) != 2:
            error("invalid vertex")
        p.append(tuple(number(x) for x in item))
    if len(set(p)) != len(p):
        error("repeated polygon vertex")
    n = len(p)
    for i in range(n):
        for j in range(i+1, n):
            if j == i+1 or (i == 0 and j == n-1):
                continue
            if intersects(p[i], p[(i+1)%n], p[j], p[(j+1)%n]):
                error("self-intersecting polygon")
    turns = [cross(p[i], p[(i+1)%n], p[(i+2)%n]) for i in range(n)]
    if not (all(x > EPS for x in turns) or all(x < -EPS for x in turns)):
        error("polygon must be strictly convex and nondegenerate")
    if area(p) <= AREA_EPS:
        error("polygon too small to review")
    return p if signed_area(p) > 0 else list(reversed(p))


def clipped(subject, clipper):
    """Clip CCW polygons by half-plane intersections; output can be empty."""
    out = list(subject)
    for a, b in zip(clipper, clipper[1:]+clipper[:1]):
        if not out:
            break
        inp, out = out, []
        prev = inp[-1]
        dprev = cross(a,b,prev)
        for curr in inp:
            dcurr = cross(a,b,curr)
            prev_in, curr_in = dprev >= -EPS, dcurr >= -EPS
            if prev_in != curr_in:
                den = dprev-dcurr
                if abs(den) > EPS:
                    t = max(0.0,min(1.0,dprev/den))
                    out.append(tuple(prev[k]+t*(curr[k]-prev[k]) for k in range(2)))
            if curr_in:
                out.append(curr)
            prev,dprev = curr,dcurr
    return out


def overlap_area(a,b):
    return min(area(a),area(b),area(clipped(a,b)))


def measurement(p, container):
    total = area(p)
    inside = overlap_area(p, container)
    outside = max(0.0,total-inside)
    return {"total_area_px2":round(total,6),"inside_area_px2":round(inside,6),"outside_area_px2":round(outside,6),"inside_fraction":round(inside/total,9),"breach":outside > AREA_EPS}


def review(data):
    exact_keys(data, {"schema_version","canvas","safe_regions","shots"})
    if data["schema_version"] != 1 or isinstance(data["schema_version"],bool):
        error("schema_version must equal 1")
    canvas = data["canvas"]
    exact_keys(canvas,{"width_px","height_px"})
    w,h = canvas["width_px"],canvas["height_px"]
    if any(isinstance(x,bool) or not isinstance(x,int) or not 1<=x<=16384 for x in (w,h)):
        error("invalid canvas dimensions")
    full = [(0.,0.),(float(w),0.),(float(w),float(h)),(0.,float(h))]
    raw_regions = data["safe_regions"]
    if not isinstance(raw_regions,dict) or not 1<=len(raw_regions)<=32:
        error("one to 32 safe regions required")
    safe = {}
    for name,obj in raw_regions.items():
        ident(name); exact_keys(obj,{"polygon"}); p=polygon(obj["polygon"])
        if any(not (0<=x<=w and 0<=y<=h) for x,y in p):
            error("safe region outside canvas")
        safe[name]=p
    shots=data["shots"]
    if not isinstance(shots,list) or not 1<=len(shots)<=120:
        error("one to 120 shots required")
    seen=set();results=[];bad=False;count=0
    for shot in shots:
        exact_keys(shot,{"id","safe_region_id","overlays"});sid=ident(shot["id"]);rid=ident(shot["safe_region_id"])
        if sid in seen or rid not in safe:error("duplicate shot or unknown safe region")
        seen.add(sid);raw=shot["overlays"]
        if not isinstance(raw,list) or not 1<=len(raw)<=24:error("one to 24 overlays per shot required")
        count+=len(raw)
        if count>600:error("too many overlays")
        polys={}; items=[]; pairs=[]
        for obj in raw:
            exact_keys(obj,{"id","polygon"});name=ident(obj["id"])
            if name in polys:error("duplicate overlay ID within shot")
            p=polygon(obj["polygon"]);polys[name]=p
            c,s=measurement(p,full),measurement(p,safe[rid]);bad=bad or c["breach"] or s["breach"]
            items.append({"id":name,"canvas":c,"safe_region":s})
        names=list(polys)
        for k,a in enumerate(names):
            for b in names[k+1:]:
                value=overlap_area(polys[a],polys[b])
                if value>AREA_EPS:
                    pairs.append({"overlay_a":a,"overlay_b":b,"intersection_area_px2":round(value,6)});bad=True
        results.append({"id":sid,"safe_region_id":rid,"overlays":items,"overlap_pairs":pairs})
    return {"schema_version":1,"status":"REVIEW_REQUIRED" if bad else "PASS_SUPPLIED_GEOMETRY","canvas":canvas,"shot_count":len(shots),"overlay_count":count,"shots":results,"limitation":"Supplied polygon geometry only; inspect rendered media separately."}


def no_constants(value):
    error("non-finite JSON number")


def no_duplicate_keys(pairs):
    d={}
    for key,value in pairs:
        if key in d:error("duplicate JSON key")
        d[key]=value
    return d


def main():
    try:
        raw=sys.stdin.buffer.read(MAX_BYTES+1)
        if len(raw)>MAX_BYTES:error("input exceeds byte budget")
        report=review(json.loads(raw.decode("utf-8"),parse_constant=no_constants,object_pairs_hook=no_duplicate_keys))
    except (ValueError,TypeError,UnicodeError,OverflowError,RecursionError) as e:
        print(json.dumps({"status":"INVALID_INPUT","error":str(e)},ensure_ascii=False));return 2
    print(json.dumps(report,ensure_ascii=False,indent=2));return int(report["status"]=="REVIEW_REQUIRED")


if __name__ == "__main__":
    raise SystemExit(main())
