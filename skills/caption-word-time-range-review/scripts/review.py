"""Validate numeric word/cue range declarations without audio or text access."""
import json
import sys

MAX_INPUT=1_048_576
MAX_DURATION=24*60*60*1000
MAX_CUES=2000
MAX_WORDS=5000
MAX_INDEX=10**9


def unique_keys(items):
    out={}
    for key,value in items:
        if key in out:
            raise ValueError("duplicate JSON key")
        out[key]=value
    return out


def exact(obj,fields):
    if not isinstance(obj,dict) or set(obj)!=fields:
        raise ValueError("unexpected or missing fields")


def integer(value,low,high):
    if type(value) is not int or not low<=value<=high:
        raise ValueError("invalid bounded integer")
    return value


def interval(row,duration):
    start=integer(row["start_ms"],0,duration)
    end=integer(row["end_ms"],1,duration)
    if end<=start:
        raise ValueError("nonpositive interval")
    return start,end


def review_timeline(rows,gap_limit,kind,structural,gaps):
    # Check declared sequence order first, then actual interval geometry in time order.
    previous_start=None
    for row in sorted(rows,key=lambda r:r["index"]):
        start=row["start_ms"]
        if previous_start is not None and start<previous_start:
            structural.append({"flag":kind+"_time_order_reversal","index":row["index"]})
        previous_start=start
    farthest_end=None
    farthest_id=None
    for row in sorted(rows,key=lambda r:(r["start_ms"],r["end_ms"],r["index"])):
        idx,start,end=row["index"],row["start_ms"],row["end_ms"]
        if farthest_end is not None:
            delta=start-farthest_end
            if delta<0:
                structural.append({"flag":kind+"_overlap","index":idx,"prior_index":farthest_id,
                                   "overlap_ms":min(end,farthest_end)-start})
            elif delta>gap_limit:
                gaps.append({"flag":kind+"_long_gap","index":idx,"prior_index":farthest_id,"gap_ms":delta})
        if farthest_end is None or end>farthest_end:
            farthest_end,farthest_id=end,idx


def evaluate(doc):
    exact(doc,{"duration_ms","expected_word_count","max_word_gap_ms","max_cue_gap_ms","cues","words"})
    duration=integer(doc["duration_ms"],1,MAX_DURATION)
    expected=integer(doc["expected_word_count"],1,MAX_WORDS)
    word_gap=integer(doc["max_word_gap_ms"],0,MAX_DURATION)
    cue_gap=integer(doc["max_cue_gap_ms"],0,MAX_DURATION)
    cues,words=doc["cues"],doc["words"]
    if not isinstance(cues,list) or not 1<=len(cues)<=MAX_CUES or not isinstance(words,list) or len(words)>MAX_WORDS:
        raise ValueError("invalid cue or word count")
    by_cue={}
    for i,row in enumerate(cues,1):
        exact(row,{"index","start_ms","end_ms","expected_word_count"})
        if integer(row["index"],1,MAX_CUES)!=i:
            raise ValueError("cue indices must be contiguous and ordered")
        interval(row,duration)
        integer(row["expected_word_count"],0,MAX_WORDS)
        by_cue[i]=row
    if sum(row["expected_word_count"] for row in cues)!=expected:
        raise ValueError("per-cue expected counts inconsistent with total")
    structural=[]
    gaps=[]
    review_timeline(cues,cue_gap,"cue",structural,gaps)
    word_by_idx={}
    by_cue_words={i:set() for i in by_cue}
    previous_index=0
    previous_cue=None
    for row in words:
        exact(row,{"index","cue_index","start_ms","end_ms"})
        idx=integer(row["index"],1,MAX_INDEX)
        cue_idx=integer(row["cue_index"],1,MAX_INDEX)
        start,end=interval(row,duration)
        if idx<previous_index:
            structural.append({"flag":"word_input_order_reversal","index":idx})
        previous_index=idx
        if idx in word_by_idx:
            structural.append({"flag":"duplicate_word_index","index":idx})
        else:
            word_by_idx[idx]=row
        if idx>expected:
            structural.append({"flag":"unexpected_word_index","index":idx})
        if cue_idx not in by_cue:
            structural.append({"flag":"unknown_cue_reference","index":idx,"cue_index":cue_idx})
            continue
        cue=by_cue[cue_idx]
        by_cue_words[cue_idx].add(idx)
        if start<cue["start_ms"] or end>cue["end_ms"]:
            structural.append({"flag":"word_outside_assigned_cue","index":idx,"cue_index":cue_idx})
    for row in sorted(word_by_idx.values(),key=lambda r:r["index"]):
        if previous_cue is not None and row["cue_index"]<previous_cue:
            structural.append({"flag":"word_cue_order_reversal","index":row["index"],"cue_index":row["cue_index"]})
        previous_cue=row["cue_index"]
    missing=sorted(set(range(1,expected+1))-set(word_by_idx))
    if missing:
        structural.append({"flag":"missing_expected_words","indices":missing})
    for cue_idx,indices in by_cue_words.items():
        actual=len(indices)
        planned=by_cue[cue_idx]["expected_word_count"]
        if actual!=planned:
            structural.append({"flag":"cue_word_count_mismatch","cue_index":cue_idx,"expected":planned,"observed_unique":actual})
    review_timeline(list(word_by_idx.values()),word_gap,"word",structural,gaps)
    return {"duration_ms":duration,"expected_word_count":expected,
            "listed_word_count":len(words),"unique_word_count":len(word_by_idx),
            "cue_count":len(cues),"structural_flags":structural,"gap_review_flags":gaps,
            "manifest_unflagged":not structural and not gaps,
            "audio_reviewed":False,"transcription_accuracy_verified":False,
            "real_synchronization_verified":False}


def parse(raw):
    if len(raw)>MAX_INPUT:
        raise ValueError("input exceeds limit")
    try:
        return evaluate(json.loads(raw,object_pairs_hook=unique_keys))
    except (RecursionError,OverflowError):
        raise ValueError("invalid input") from None


def main():
    try:
        result=parse(sys.stdin.buffer.read(MAX_INPUT+1))
    except (ValueError,UnicodeError):
        print("Invalid word/cue metadata; verify exact schema, counts, bounds and cue indices.",file=sys.stderr)
        return 2
    print(json.dumps(result,allow_nan=False,indent=2))
    return 0 if result["manifest_unflagged"] else 3


if __name__=="__main__":
    sys.exit(main())
