"""Review explicit word-width/gap arithmetic against declared line breaks."""
from decimal import Decimal, DecimalException
import json
import re
import sys
MAX_INPUT=1_048_576


def keys(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError("duplicate JSON field")
        d[k]=v
    return d


def exact(o,fields):
    if not isinstance(o,dict) or set(o)!=fields:raise ValueError("invalid fields")


def number(v,positive=False):
    if type(v) is int:v=Decimal(v)
    if not isinstance(v,Decimal) or not v.is_finite() or not 0<=v<=10000 or positive and not v>0:
        raise ValueError("invalid bounded pixel value")
    # Cap fractional precision so decimal summation is exact under context precision.
    if not -6 <= v.as_tuple().exponent <= 6:raise ValueError("pixel precision exceeds 6 decimal places")
    return v


def evaluate(doc):
    exact(doc,{"captions"})
    captions=doc["captions"]
    if not isinstance(captions,list) or not 1<=len(captions)<=200:raise ValueError("invalid caption count")
    seen=set()
    reports=[]
    for row in captions:
        exact(row,{"id","word_widths_px","gap_widths_px","break_after_word_indices","safe_width_px","max_lines"})
        ident=row["id"]
        if not isinstance(ident,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}",ident) or ident in seen:
            raise ValueError("invalid/duplicate opaque ID")
        seen.add(ident)
        words,gaps,breaks=row["word_widths_px"],row["gap_widths_px"],row["break_after_word_indices"]
        if not isinstance(words,list) or not 1<=len(words)<=100 or not isinstance(gaps,list) or len(gaps)!=len(words)-1:
            raise ValueError("invalid widths/gaps")
        words=[number(v,True) for v in words];gaps=[number(v) for v in gaps]
        safe=number(row["safe_width_px"],True)
        max_lines=row["max_lines"]
        if type(max_lines) is not int or not 1<=max_lines<=100 or not isinstance(breaks,list) or len(breaks)>len(words)-1:
            raise ValueError("invalid break/max-lines declaration")
        prev=0
        for b in breaks:
            if type(b) is not int or not prev<b<len(words):raise ValueError("invalid break order")
            prev=b
        lines=[];start=0
        for end in breaks+[len(words)]:
            width=sum(words[start:end],Decimal(0))+sum(gaps[start:max(start,end-1)],Decimal(0))
            lines.append({"first_word_index":start+1,"last_word_index":end,"estimated_width_px":float(width),
                          "overflow_px":float(max(Decimal(0),width-safe)),"overflow":width>safe})
            start=end
        exceeds=len(lines)>max_lines
        reports.append({"id":ident,"line_count":len(lines),"max_lines_exceeded":exceeds,
                        "safe_width_px":float(safe),"lines":lines,
                        "review_flag":exceeds or any(line["overflow"] for line in lines)})
    return {"caption_count":len(captions),"flagged_caption_count":sum(r["review_flag"] for r in reports),
            "captions":reports,"actual_render_reviewed":False,"linguistic_linebreak_verified":False}


def parse(raw):
    if len(raw)>MAX_INPUT:raise ValueError("input limit")
    try:return evaluate(json.loads(raw,object_pairs_hook=keys,parse_float=Decimal))
    except (OverflowError,RecursionError,DecimalException):raise ValueError("invalid JSON") from None


def main():
    try:r=parse(sys.stdin.buffer.read(MAX_INPUT+1))
    except (ValueError,UnicodeError):
        print("Invalid line plan; verify exact fields, width bounds and break positions.",file=sys.stderr);return 2
    print(json.dumps(r,allow_nan=False,indent=2))
    return 3 if r["flagged_caption_count"] else 0

if __name__=="__main__":sys.exit(main())
