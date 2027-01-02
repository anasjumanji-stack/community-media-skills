"""Review uncertainty-bracketed observed action timing against declared beat windows."""
import json
import re
import sys

MAX_BYTES=262144
NAME=re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", re.ASCII)


def unique(pairs):
    d={}
    for k,v in pairs:
        if k in d:
            raise ValueError("duplicate key")
        d[k]=v
    return d


def ident(s):
    if type(s) is not str or not NAME.fullmatch(s):
        raise ValueError("invalid ID")
    return s


def ms(v):
    if type(v) is not int or not 0<=v<=359999999:
        raise ValueError("invalid milliseconds")
    return v


def interval(v):
    if type(v) is not list or len(v)!=2:
        raise ValueError("invalid interval")
    a,b=map(ms,v)
    if a>b:
        raise ValueError("reversed interval")
    return a,b


def review(raw):
    if not 0<len(raw)<=MAX_BYTES:
        raise ValueError("input size")
    d=json.loads(raw.decode("utf-8"),object_pairs_hook=unique)
    if type(d) is not dict or set(d)!={"shots","observed"}:
        raise ValueError("fields")
    shots,observed=d["shots"],d["observed"]
    if type(shots) is not list or not 1<=len(shots)<=100 or type(observed) is not list or len(observed)>500:
        raise ValueError("input counts")
    plan={};shot_ids=set();prev_end=-1
    for shot in shots:
        if type(shot) is not dict or set(shot)!={"id","span_ms","beats"}:
            raise ValueError("shot fields")
        sid=ident(shot["id"]);a,b=interval(shot["span_ms"])
        if sid in shot_ids or not a<b or a<prev_end:
            raise ValueError("shot ID/interval")
        shot_ids.add(sid);prev_end=b
        beats=shot["beats"]
        if type(beats) is not list or not 1<=len(beats)<=50:
            raise ValueError("beat count")
        previous_latest=-1
        for beat in beats:
            if type(beat) is not dict or set(beat)!={"id","window_ms"}:
                raise ValueError("beat fields")
            bid=ident(beat["id"]);lo,hi=interval(beat["window_ms"])
            if (sid,bid) in plan or not a<=lo<=hi<b or lo<=previous_latest:
                raise ValueError("overlapping/reversed beat window")
            plan[(sid,bid)]=(lo,hi,a,b)
            previous_latest=hi
            if len(plan)>500:
                raise ValueError("too many beats")
    evidence={}
    for row in observed:
        if type(row) is not dict or set(row)!={"shot_id","beat_id","bracket_ms"}:
            raise ValueError("observation fields")
        key=(ident(row["shot_id"]),ident(row["beat_id"]))
        if key not in plan or key in evidence:
            raise ValueError("unexpected/duplicate observation")
        evidence[key]=None if row["bracket_ms"] is None else interval(row["bracket_ms"])
    results=[]
    for key,(lo,hi,a,b) in plan.items():
        bracket=evidence.get(key)
        if bracket is None:
            status="UNKNOWN";reason="missing_observation"
        else:
            x,y=bracket
            if not a<=x<=y<b:
                status="UNKNOWN";reason="observation_bracket_crosses_shot_boundary"
            elif lo<=x<=y<=hi:
                status="WITHIN_WINDOW";reason="whole_bracket_within_window"
            elif y<lo or x>hi:
                status="OUTSIDE_WINDOW";reason="whole_bracket_disjoint_from_window"
            else:
                status="UNKNOWN";reason="bracket_straddles_window_boundary"
        results.append({"shot_id":key[0],"beat_id":key[1],"planned_window_ms":[lo,hi],
                        "observed_bracket_ms":list(bracket) if bracket is not None else None,
                        "status":status,"reason":reason})
    counts={k:sum(row["status"]==k for row in results) for k in ("WITHIN_WINDOW","OUTSIDE_WINDOW","UNKNOWN")}
    overall="REVIEW_REQUIRED" if counts["OUTSIDE_WINDOW"] else "UNKNOWN" if counts["UNKNOWN"] else "ALL_BRACKETS_WITHIN_WINDOWS"
    return {"status":overall,"counts":counts,"beats":results,"visual_approval":False}


def main():
    try:
        result=review(sys.stdin.buffer.read(MAX_BYTES+1))
    except (ValueError,TypeError,RecursionError,UnicodeError):
        print('{"status":"INVALID_INPUT","visual_approval":false}')
        return 2
    print(json.dumps(result))
    return 0 if result["status"]=="ALL_BRACKETS_WITHIN_WINDOWS" else 1


if __name__=="__main__":
    sys.exit(main())
