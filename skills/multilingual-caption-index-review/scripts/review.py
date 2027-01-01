"""Compare declared caption index sequences and review statuses only."""
import json
import re
import sys
MAX_INPUT=1_048_576


def keys(pairs):
    d={}
    for k,v in pairs:
        if k in d: raise ValueError("duplicate JSON field")
        d[k]=v
    return d


def exact(o,fields):
    if not isinstance(o,dict) or set(o)!=fields: raise ValueError("unexpected field")


def ident(v):
    if not isinstance(v,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}",v): raise ValueError("invalid opaque cue ID")
    return v


def lang(v):
    if not isinstance(v,str) or not re.fullmatch(r"[a-zA-Z]{2,3}(?:-[A-Za-z0-9]{2,8}){0,3}",v):
        raise ValueError("invalid language label")
    return v.casefold()


def evaluate(doc):
    exact(doc,{"reference_language","reference_cue_ids","tracks"})
    reference_lang=lang(doc["reference_language"])
    reference=doc["reference_cue_ids"]
    tracks=doc["tracks"]
    if not isinstance(reference,list) or not 1<=len(reference)<=2000 or not isinstance(tracks,list) or not 1<=len(tracks)<=20:
        raise ValueError("invalid manifest count")
    reference=[ident(i) for i in reference]
    positions={cue:i for i,cue in enumerate(reference)}
    if len(positions)!=len(reference):raise ValueError("duplicate reference ID")
    seen_lang={reference_lang}
    reports=[]
    total=0
    for track in tracks:
        exact(track,{"language","cues"})
        tag=lang(track["language"])
        if tag in seen_lang:raise ValueError("duplicate/reference language track")
        seen_lang.add(tag)
        cues=track["cues"]
        if not isinstance(cues,list) or len(cues)>2000:raise ValueError("invalid target cue count")
        total+=len(cues)
        if total>5000:raise ValueError("total target cue limit")
        seen=set()
        duplicate=set()
        extra=set()
        nonreviewed=[]
        known_order=[]
        for row in cues:
            exact(row,{"id","review_status"})
            cue=ident(row["id"])
            status=row["review_status"]
            if not isinstance(status,str) or status not in ("reviewed","pending","unknown","rejected"):
                raise ValueError("invalid review declaration")
            first=cue not in seen
            if not first:duplicate.add(cue)
            seen.add(cue)
            if cue not in positions:extra.add(cue)
            elif first:known_order.append(cue)
            if status!="reviewed":nonreviewed.append({"id":cue,"review_status":status})
        missing=[c for c in reference if c not in seen]
        wanted_order=[c for c in reference if c in seen]
        order_drift=known_order!=wanted_order
        report={"language":track["language"],"listed_cue_count":len(cues),
                "missing_ids":missing,"extra_ids":sorted(extra),"duplicate_ids":sorted(duplicate),
                "order_drift":order_drift,"declared_nonreviewed":nonreviewed,
                "index_coverage_complete":not (missing or extra or duplicate or order_drift),
                "declared_translation_review_complete":not (missing or extra or duplicate or order_drift or nonreviewed)}
        reports.append(report)
    flagged=sum(not r["declared_translation_review_complete"] for r in reports)
    return {"reference_cue_count":len(reference),"target_track_count":len(tracks),
            "flagged_track_count":flagged,"tracks":reports,
            "translation_quality_verified":False,"sync_verified":False,"review_evidence_verified":False}


def parse(raw):
    if len(raw)>MAX_INPUT:raise ValueError("input limit")
    try:return evaluate(json.loads(raw,object_pairs_hook=keys))
    except (OverflowError,RecursionError):raise ValueError("invalid JSON") from None


def main():
    try:r=parse(sys.stdin.buffer.read(MAX_INPUT+1))
    except (ValueError,UnicodeError):
        print("Invalid caption index manifest; verify exact fields, labels, cue IDs and limits.",file=sys.stderr);return 2
    print(json.dumps(r,allow_nan=False,indent=2))
    return 3 if r["flagged_track_count"] else 0

if __name__=="__main__":sys.exit(main())
