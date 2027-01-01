"""Normalize explicitly parsed numeric caption tokens without linguistic inference."""
import json
import re
import sys

MAX_INPUT=1_048_576
DECIMAL_MARKS=(".",",","٫",None)
GROUP_MARKS=(".",",","٬"," ","\u202f",None)
DIGITS=str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹","01234567890123456789")


def keys(pairs):
    result={}
    for key,value in pairs:
        if key in result:raise ValueError("duplicate JSON field")
        result[key]=value
    return result


def exact(o,fields):
    if not isinstance(o,dict) or set(o)!=fields:raise ValueError("unexpected fields")


def normalize(row):
    exact(row,{"token","decimal_mark","group_mark"})
    token,decimal,group=row["token"],row["decimal_mark"],row["group_mark"]
    if not isinstance(token,str) or not 1<=len(token)<=64 or decimal not in DECIMAL_MARKS or group not in GROUP_MARKS:
        raise ValueError("invalid token declaration")
    if decimal is not None and decimal==group:raise ValueError("ambiguous identical marks")
    # Reject arbitrary characters without echoing nonnumeric content.
    permitted=set("0123456789٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹+-−.,٫٬ \u202f")
    if any(c not in permitted for c in token):raise ValueError("non-numeric characters")
    value=token.translate(DIGITS)
    sign=""
    if value and value[0] in "+-−":
        if value[0] in "-−":sign="-"
        value=value[1:]
    if not value:return None
    if decimal is not None and decimal in value:
        if value.count(decimal)!=1:return None
        whole,fraction=value.split(decimal)
        if not re.fullmatch(r"[0-9]+",fraction):return None
    else:whole,fraction=value,""
    if group is not None and group in whole:
        groups=whole.split(group)
        if not re.fullmatch(r"[0-9]{1,3}",groups[0]) or any(not re.fullmatch(r"[0-9]{3}",g) for g in groups[1:]):return None
        whole="".join(groups)
    if not re.fullmatch(r"[0-9]+",whole):return None
    whole=whole.lstrip("0") or "0"
    fraction=fraction.rstrip("0")
    if whole=="0" and not fraction:sign=""
    return sign+whole+("."+fraction if fraction else "")


def evaluate(doc):
    exact(doc,{"pairs"})
    pairs=doc["pairs"]
    if not isinstance(pairs,list) or not 1<=len(pairs)<=1000:raise ValueError("invalid pair count")
    seen=set();total=0;reports=[]
    for pair in pairs:
        exact(pair,{"id","source","candidate"})
        ident=pair["id"]
        if not isinstance(ident,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}",ident) or ident in seen:
            raise ValueError("invalid duplicate/opaque cue ID")
        seen.add(ident)
        source,target=pair["source"],pair["candidate"]
        if not isinstance(source,list) or not isinstance(target,list) or max(len(source),len(target))>20:
            raise ValueError("invalid token count")
        total+=len(source)+len(target)
        if total>5000:raise ValueError("total token limit")
        left=[normalize(row) for row in source];right=[normalize(row) for row in target]
        positions=[]
        for i in range(max(len(left),len(right))):
            a=left[i] if i<len(left) else None;b=right[i] if i<len(right) else None
            flags=[]
            if i>=len(left):flags.append("source_position_missing")
            elif a is None:flags.append("source_invalid_numeric_format")
            if i>=len(right):flags.append("candidate_position_missing")
            elif b is None:flags.append("candidate_invalid_numeric_format")
            if a is not None and b is not None and a!=b:flags.append("numeric_value_mismatch")
            positions.append({"position":i+1,"source_normalized":a,"candidate_normalized":b,"flags":flags})
        reports.append({"cue_id":ident,"source_token_count":len(source),"candidate_token_count":len(target),
                        "positions":positions,"review_flag":any(x["flags"] for x in positions)})
    return {"paired_cue_count":len(reports),"flagged_cue_count":sum(r["review_flag"] for r in reports),
            "pairs":reports,"linguistic_accuracy_verified":False,"unit_or_context_verified":False}


def parse(raw):
    if len(raw)>MAX_INPUT:raise ValueError("input limit")
    try:return evaluate(json.loads(raw,object_pairs_hook=keys))
    except (OverflowError,RecursionError):raise ValueError("invalid JSON") from None


def main():
    try:r=parse(sys.stdin.buffer.read(MAX_INPUT+1))
    except (ValueError,UnicodeError):
        print("Invalid numeric manifest; verify cue IDs, permitted numeric strings and declared marks.",file=sys.stderr);return 2
    print(json.dumps(r,allow_nan=False,ensure_ascii=True,indent=2));return 3 if r["flagged_cue_count"] else 0
if __name__=="__main__":sys.exit(main())
