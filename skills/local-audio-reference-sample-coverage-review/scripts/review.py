#!/usr/bin/env python3
"""Compare explicitly selected reference PCM frames to candidate at a fixed declared offset."""
import argparse,hashlib,json,sys,wave
from pcm_io import ReviewError,open_wav,read_meta
MAX_CHUNKS=8192

def validate(start,end,candidate_start,chunk):
    if sys.byteorder!="little":raise ReviewError("exact_little_endian_pcm_host_required")
    if any(type(x) is not int for x in (start,end,candidate_start,chunk)):
        raise ReviewError("frame_offsets_must_be_integers")
    if not 0<=start<end<=32_000_000 or not 0<=candidate_start<=32_000_000:
        raise ReviewError("invalid_selected_frame_range")
    if not 64<=chunk<=65536:raise ReviewError("invalid_fixed_chunk_frames")
    if (end-start+chunk-1)//chunk>MAX_CHUNKS:raise ReviewError("selected_chunk_count_bounds_exceeded")

def meta(ch,w,rate,frames):
    return dict(channels=ch,bits_per_sample=w*8,sample_rate_hz=rate,frames=frames,duration_seconds=round(frames/rate,8))

def analyze(reference_handle,candidate_handle,start,end,candidate_start,chunk):
    validate(start,end,candidate_start,chunk);expected=end-start
    try:
        with wave.open(reference_handle,"rb") as ref,wave.open(candidate_handle,"rb") as can:
            ac,aw,ar,an=read_meta(ref);bc,bw,br,bn=read_meta(can)
            am=meta(ac,aw,ar,an);bm=meta(bc,bw,br,bn)
            if end>an:raise ReviewError("selected_reference_range_outside_wave")
            if candidate_start>bn:raise ReviewError("candidate_start_outside_wave")
            differences=[k for k in ("channels","bits_per_sample","sample_rate_hz") if am[k]!=bm[k]]
            if differences:
                return 1,dict(status="review",reason="pcm_format_mismatch_no_comparison",format_match=False,
                              format_differences=differences,reference=am,candidate=bm,reference_start_frame=start,
                              reference_end_frame_exclusive=end,candidate_start_frame=candidate_start,
                              expected_reference_frames=expected,compared_frames=None,identical_frames=None,
                              first_difference=None,complete_exact_selected_pcm_coverage=False)
            available=min(expected,bn-candidate_start);unit=ac*aw
            ref.setpos(start);can.setpos(candidate_start)
            sha_ref=hashlib.sha256();sha_can=hashlib.sha256()
            pos=0;equal_frames=0;different_frames=0;equal_chunks=0;unequal_chunks=0;first=None
            while pos<expected:
                n=min(chunk,expected-pos);m=min(n,max(0,available-pos))
                a=ref.readframes(n);b=can.readframes(m) if m else b""
                if len(a)!=n*unit or len(b)!=m*unit:raise ReviewError("truncated_pcm_data")
                sha_ref.update(a);sha_can.update(b)
                identical_prefix=a[:m*unit]==b
                if identical_prefix:equal_frames+=m
                else:
                    for j in range(m):
                        k=j*unit
                        if a[k:k+unit]==b[k:k+unit]:equal_frames+=1
                        else:
                            different_frames+=1
                            if first is None:first=dict(relative_frame=pos+j,reference_frame=start+pos+j,
                                candidate_frame=candidate_start+pos+j,kind="pcm_bytes_differ")
                if n==m and identical_prefix:equal_chunks+=1
                else:unequal_chunks+=1
                if m<n and first is None:
                    first=dict(relative_frame=pos+m,reference_frame=start+pos+m,candidate_frame=candidate_start+pos+m,
                               kind="candidate_frame_absent")
                pos+=n
    except (wave.Error,EOFError,OSError,ValueError,OverflowError) as e:raise ReviewError("invalid_or_unsupported_wave") from e
    missing=expected-available;complete=missing==0 and different_frames==0
    if first is not None:
        first["reference_seconds"]=round(first["reference_frame"]/ar,8)
        first["candidate_expected_seconds"]=round(first["candidate_frame"]/ar,8)
    report=dict(status="complete" if complete else "review",
                reason="exact_selected_pcm_coverage" if complete else "candidate_range_short" if missing else "selected_pcm_bytes_differ",
                format_match=True,format_differences=[],reference=am,candidate=bm,reference_start_frame=start,reference_end_frame_exclusive=end,
                candidate_start_frame=candidate_start,candidate_expected_end_frame_exclusive=candidate_start+expected,
                candidate_available_end_frame_exclusive=candidate_start+available,
                expected_reference_frames=expected,compared_frames=available,identical_frames=equal_frames,
                different_compared_frames=different_frames,missing_candidate_frames=missing,
                available_frame_fraction=round(available/expected,9),exact_frame_fraction_of_reference=round(equal_frames/expected,9),
                candidate_leading_uncompared_frames=candidate_start,
                candidate_trailing_uncompared_frames=max(0,bn-(candidate_start+expected)),
                chunk_frames=chunk,matching_chunk_count=equal_chunks,differing_or_short_chunk_count=unequal_chunks,
                first_difference=first,reference_selected_pcm_sha256=sha_ref.hexdigest(),
                candidate_compared_pcm_sha256=sha_can.hexdigest(),complete_exact_selected_pcm_coverage=complete,
                limits="exact PCM bytes in caller-declared frame range at fixed candidate offset only; no alignment search, tolerance, decoded lossy equivalence, source rights, timing, pronunciation or whole-file content claim")
    return (0 if complete else 1),report
def review(root,reference,candidate,start,end,candidate_start,chunk):
    validate(start,end,candidate_start,chunk)
    with open_wav(root,reference) as a,open_wav(root,candidate) as b:return analyze(a,b,start,end,candidate_start,chunk)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--root",required=True);p.add_argument("--reference",required=True);p.add_argument("--candidate",required=True)
    p.add_argument("--reference-start-frame",required=True,type=int);p.add_argument("--reference-end-frame-exclusive",required=True,type=int)
    p.add_argument("--candidate-start-frame",required=True,type=int);p.add_argument("--chunk-frames",required=True,type=int)
    a=p.parse_args()
    try:code,result=review(a.root,a.reference,a.candidate,a.reference_start_frame,a.reference_end_frame_exclusive,a.candidate_start_frame,a.chunk_frames)
    except ReviewError as e:code,result=2,dict(status="invalid_or_unavailable",reason=str(e))
    print(json.dumps(result,allow_nan=False,separators=(",",":")));return code
if __name__=="__main__":sys.exit(main())
