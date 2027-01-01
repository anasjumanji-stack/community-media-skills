"""Review manually preferred punctuation boundary labels for selected anchors."""
import json
import re
import sys
MAX_INPUT=1_048_576
PRE= ("preferred","allowed","avoid","unknown")


def keys(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError("duplicate JSON field")
        d[k]=v
    return d


def exact(o,fields):
    if not isinstance(o,dict) or set(o)!=fields:raise ValueError("invalid fields")


def ident(v):
    if not isinstance(v,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}",v):raise ValueError("invalid opaque ID")
    return v


def evaluate(doc):
    exact(doc,{"captions"})
    rows=doc["captions"]
    if not isinstance(rows,list) or not 1<=len(rows)<=200:raise ValueError("invalid caption count")
    seen=set();total=0;reports=[]
    for row in rows:
        exact(row,{"id","tokens","boundaries","selected_break_after"})
        caption=ident(row["id"])
        if caption in seen:raise ValueError("duplicate caption ID")
        seen.add(caption)
        tokens,boundaries,selected=row["tokens"],row["boundaries"],row["selected_break_after"]
        if not isinstance(tokens,list) or not 1<=len(tokens)<=100:
            raise ValueError("invalid token count")
        total+=len(tokens)
        if total>5000:raise ValueError("total token limit")
        tokens=[ident(t) for t in tokens]
        if len(tokens)!=len(set(tokens)):raise ValueError("duplicate token ID")
        internal=tokens[:-1]
        position={t:i for i,t in enumerate(internal)}
        if not isinstance(boundaries,list) or len(boundaries)>len(internal) or not isinstance(selected,list) or len(selected)>len(internal):
            raise ValueError("invalid boundary counts")
        declared={}
        for boundary in boundaries:
            exact(boundary,{"after_token_id","preference"})
            anchor=ident(boundary["after_token_id"]);pref=boundary["preference"]
            if anchor not in position or anchor in declared or pref not in PRE:
                raise ValueError("invalid or duplicate internal boundary declaration")
            declared[anchor]=pref
        selected=[ident(t) for t in selected]
        if any(t not in position for t in selected) or len(selected)!=len(set(selected)) or selected!=sorted(selected,key=position.get):
            raise ValueError("invalid selected break order or anchor")
        missing=[t for t in internal if t not in declared]
        unknown=[t for t in internal if declared.get(t)=="unknown"]
        selected_issues=[{"anchor":t,"declared_preference":declared.get(t),
                          "flag":"selected_boundary_missing" if t not in declared else "selected_boundary_"+declared[t]}
                         for t in selected if declared.get(t) not in ("allowed","preferred")]
        preferred_unused=[t for t in internal if declared.get(t)=="preferred" and t not in selected]
        reports.append({"caption_id":caption,"token_count":len(tokens),"selected_break_after":selected,
                        "missing_boundary_declarations":missing,"unknown_boundary_declarations":unknown,
                        "selected_boundary_flags":selected_issues,"unselected_preferred_options":preferred_unused,
                        "review_flag":bool(missing or unknown or selected_issues)})
    return {"caption_count":len(reports),"flagged_caption_count":sum(r["review_flag"] for r in reports),
            "captions":reports,"linguistic_correctness_verified":False,"actual_line_layout_verified":False}


def parse(raw):
    if len(raw)>MAX_INPUT:raise ValueError("input limit")
    try:return evaluate(json.loads(raw,object_pairs_hook=keys))
    except (OverflowError,RecursionError):raise ValueError("invalid JSON") from None


def main():
    try:r=parse(sys.stdin.buffer.read(MAX_INPUT+1))
    except (ValueError,UnicodeError):
        print("Invalid break plan; verify opaque IDs, internal anchor order and preference labels.",file=sys.stderr);return 2
    print(json.dumps(r,allow_nan=False,indent=2));return 3 if r["flagged_caption_count"] else 0
if __name__=="__main__":sys.exit(main())
