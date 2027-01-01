"""Subtract declared caption intervals from reviewed speech-activity intervals."""
import json
import sys
MAX_INPUT=1_048_576
MAX_DURATION=86_400_000
MAX_LIST=2000


def keys(pairs):
    d={}
    for k,v in pairs:
        if k in d: raise ValueError("duplicate field")
        d[k]=v
    return d


def exact(o,fields):
    if not isinstance(o,dict) or set(o)!=fields: raise ValueError("invalid fields")


def integer(v,lo,hi):
    if type(v) is not int or not lo<=v<=hi: raise ValueError("invalid integer")
    return v


def merged(rows,duration):
    if not isinstance(rows,list) or len(rows)>MAX_LIST: raise ValueError("invalid interval count")
    output=[]
    previous=-1
    for row in rows:
        exact(row,{"start_ms","end_ms"})
        a,b=integer(row["start_ms"],0,duration),integer(row["end_ms"],1,duration)
        if a<previous or a>=b: raise ValueError("interval order or bounds")
        previous=a
        if output and a<=output[-1][1]: output[-1]=(output[-1][0],max(output[-1][1],b))
        else: output.append((a,b))
    return output


def subtract(speech,cues):
    result=[]
    j=0
    for start,end in speech:
        while j<len(cues) and cues[j][1]<=start: j+=1
        pointer=start
        k=j
        while k<len(cues) and cues[k][0]<end:
            a,b=cues[k]
            if a>pointer: result.append((pointer,min(a,end)))
            pointer=max(pointer,b)
            if pointer>=end: break
            k+=1
        if pointer<end: result.append((pointer,end))
        j=k
    return result


def evaluate(doc):
    exact(doc,{"duration_ms","min_uncovered_review_ms","speech_spans","caption_cues"})
    duration=integer(doc["duration_ms"],1,MAX_DURATION)
    threshold=integer(doc["min_uncovered_review_ms"],1,MAX_DURATION)
    speech=merged(doc["speech_spans"],duration)
    cues=merged(doc["caption_cues"],duration)
    uncovered=subtract(speech,cues)
    speech_ms=sum(b-a for a,b in speech)
    uncovered_ms=sum(b-a for a,b in uncovered)
    reviewed=[{"start_ms":a,"end_ms":b,"uncovered_ms":b-a,"review_flag":b-a>=threshold} for a,b in uncovered]
    flags=sum(r["review_flag"] for r in reviewed)
    return {"declared_speech_ms":speech_ms,"covered_speech_ms":speech_ms-uncovered_ms,"uncovered_speech_ms":uncovered_ms,
            "speech_coverage_fraction":None if speech_ms==0 else (speech_ms-uncovered_ms)/speech_ms,
            "long_uncovered_count":flags,"uncovered_intervals":reviewed,
            "missing_speech_evidence":speech_ms==0,"review_flag":speech_ms==0 or bool(flags),
            "audio_reviewed":False,"caption_accuracy_verified":False}


def parse(raw):
    if len(raw)>MAX_INPUT: raise ValueError("input limit")
    try: return evaluate(json.loads(raw,object_pairs_hook=keys))
    except (RecursionError,OverflowError): raise ValueError("invalid JSON") from None


def main():
    try:r=parse(sys.stdin.buffer.read(MAX_INPUT+1))
    except (ValueError,UnicodeError):
        print("Invalid timing manifest; verify sorted interval schema and bounds.",file=sys.stderr);return 2
    print(json.dumps(r,allow_nan=False,indent=2))
    return 3 if r["review_flag"] else 0

if __name__=="__main__":sys.exit(main())
