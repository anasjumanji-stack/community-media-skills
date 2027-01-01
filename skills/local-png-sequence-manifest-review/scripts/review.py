"""Offline numeric frame-manifest review. No actual media access."""
import fractions
import json
import re
import sys

MAX_INPUT = 1_048_576
MAX_FRAMES = 5000
MAX_INDEX = 10**9
MAX_FRAME_BYTES = 64 * 1024 * 1024


def unique_keys(items):
    result = {}
    for k,v in items:
        if k in result:
            raise ValueError("duplicate JSON key")
        result[k]=v
    return result


def exact(obj,keys):
    if not isinstance(obj,dict) or set(obj)!=keys:
        raise ValueError("unexpected fields")


def integer(value,low,high):
    if type(value) is not int or not low<=value<=high:
        raise ValueError("integer outside bounds")
    return value


def dimensions(obj):
    w,h = integer(obj["width"],1,16384),integer(obj["height"],1,16384)
    if w*h>64_000_000:
        raise ValueError("dimensions exceed bound")
    return w,h


def duration(count,fps):
    value=fractions.Fraction(count,1)/fps
    return {"numerator":value.numerator,"denominator":value.denominator,"approx_seconds":float(value)}


def evaluate(doc):
    exact(doc,{"start_index","expected_frame_count","width","height","fps_num","fps_den","frames"})
    start=integer(doc["start_index"],0,MAX_INDEX)
    count=integer(doc["expected_frame_count"],1,MAX_FRAMES)
    if start+count-1>MAX_INDEX:
        raise ValueError("expected index end exceeds bound")
    expected_dims=dimensions(doc)
    fps=fractions.Fraction(integer(doc["fps_num"],1,1_000_000),integer(doc["fps_den"],1,100100))
    if not 1<=fps<=240:
        raise ValueError("frame rate outside bounds")
    rows=doc["frames"]
    if not isinstance(rows,list) or len(rows)>MAX_FRAMES:
        raise ValueError("invalid frame list")
    expected=set(range(start,start+count))
    indexed={}
    by_hash={}
    dimension_mismatches=[]
    hash_conflicts=set()
    duplicate_indices=set()
    byte_sum=0
    for row in rows:
        exact(row,{"index","width","height","size_bytes","sha256"})
        idx=integer(row["index"],0,MAX_INDEX)
        dims=dimensions(row)
        size=integer(row["size_bytes"],1,MAX_FRAME_BYTES)
        sha=row["sha256"]
        if not isinstance(sha,str) or not re.fullmatch(r"[0-9a-f]{64}",sha):
            raise ValueError("invalid SHA-256 declaration")
        if idx in indexed:
            duplicate_indices.add(idx)
        else:
            indexed[idx]=(sha,dims,size)
        if dims!=expected_dims:
            dimension_mismatches.append(idx)
        byte_sum += size
        group=by_hash.setdefault(sha,{"indices":set(),"metadata":(dims,size)})
        group["indices"].add(idx)
        if group["metadata"]!=(dims,size):
            hash_conflicts.add(sha)
    observed=set(indexed)
    missing=sorted(expected-observed)
    unexpected=sorted(observed-expected)
    repeat_groups=[{"indices":sorted(g["indices"]),"sha256":sha} for sha,g in sorted(by_hash.items())
                   if len(g["indices"])>1]
    structural=bool(missing or unexpected or duplicate_indices or dimension_mismatches or hash_conflicts)
    return {"expected_start_index":start,"expected_end_index":start+count-1,
            "expected_frame_count":count,"listed_record_count":len(rows),
            "unique_expected_indices_observed":len(observed&expected),
            "missing_indices":missing,"unexpected_indices":unexpected,
            "duplicate_indices":sorted(duplicate_indices),
            "dimension_mismatch_indices":sorted(set(dimension_mismatches)),
            "contradictory_hash_metadata":sorted(hash_conflicts),
            "repeated_hash_groups":repeat_groups,
            "declared_frame_rate":{"numerator":fps.numerator,"denominator":fps.denominator},
            "nominal_planned_duration":duration(count,fps),
            "unique_expected_index_coverage_duration":duration(len(observed&expected),fps),
            "declared_bytes_including_duplicate_records":byte_sum,
            "structural_hold":structural,"content_repeat_review":bool(repeat_groups),
            "actual_files_verified":False,"encoded_duration_verified":False,"visual_quality_certified":False}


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
        print("Invalid manifest; verify exact schema, dimensions, sizes, hashes and frame rate.",file=sys.stderr)
        return 2
    print(json.dumps(result,allow_nan=False,indent=2))
    return 3 if result["structural_hold"] or result["content_repeat_review"] else 0


if __name__=="__main__":
    sys.exit(main())
