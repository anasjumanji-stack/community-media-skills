#!/usr/bin/env python3
"""Compare exact decoded PCM frame bytes of two explicit local same-format WAVs by fixed chunks."""
import argparse
import hashlib
import json
import sys
import wave
from pcm_io import ReviewError,open_wav,read_meta
MAX_CHUNKS=8192

def validate_chunk(chunk_frames):
    if type(chunk_frames) is not int or not 64<=chunk_frames<=65536:
        raise ReviewError("invalid_fixed_chunk_frames")
    if sys.byteorder!="little":
        raise ReviewError("exact_little_endian_pcm_host_required")

def metadata(ch,w,rate,frames):
    return dict(channels=ch,bits_per_sample=w*8,sample_rate_hz=rate,frames=frames,duration_seconds=round(frames/rate,8))

def compare(left_handle,right_handle,chunk_frames):
    validate_chunk(chunk_frames)
    try:
        with wave.open(left_handle,"rb") as left,wave.open(right_handle,"rb") as right:
            lc,lw,lr,ln=read_meta(left);rc,rw,rr,rn=read_meta(right)
            lm=metadata(lc,lw,lr,ln);rm=metadata(rc,rw,rr,rn)
            differences=[key for key in ("channels","bits_per_sample","sample_rate_hz") if lm[key]!=rm[key]]
            if differences:
                return 1,dict(status="review",reason="pcm_format_mismatch_no_chunk_comparison",format_match=False,
                              shape_match=False,format_differences=differences,left=lm,right=rm,frame_count_match=ln==rn,
                              chunk_frames=chunk_frames,first_differing_frame=None,first_difference_kind=None,chunks=[],
                              limits="format differs; frame bytes are not compared or aligned")
            if (max(ln,rn)+chunk_frames-1)//chunk_frames>MAX_CHUNKS:raise ReviewError("chunk_count_bounds_exceeded")
            unit=lc*lw;sha_l=hashlib.sha256();sha_r=hashlib.sha256();pos=0;chunks=[];first=None;kind=None
            while pos<max(ln,rn):
                kl=min(chunk_frames,max(0,ln-pos));kr=min(chunk_frames,max(0,rn-pos))
                a=left.readframes(kl) if kl else b"";b=right.readframes(kr) if kr else b""
                if len(a)!=kl*unit or len(b)!=kr*unit:raise ReviewError("truncated_pcm_data")
                sha_l.update(a);sha_r.update(b)
                equal=kl==kr and a==b
                row=dict(start_frame=pos,left_end_frame_exclusive=pos+kl if kl else None,
                         right_end_frame_exclusive=pos+kr if kr else None,left_frames=kl,right_frames=kr,
                         left_pcm_sha256=hashlib.sha256(a).hexdigest() if kl else None,
                         right_pcm_sha256=hashlib.sha256(b).hexdigest() if kr else None,equal=equal)
                if not equal:
                    # First differing common frame (not first differing byte), or first frame absent on one side.
                    mismatch=None;common=min(kl,kr)
                    for j in range(common):
                        at=j*unit
                        if a[at:at+unit]!=b[at:at+unit]:mismatch=j;break
                    if mismatch is not None:row["first_differing_frame"]=pos+mismatch;row["first_difference_kind"]="pcm_bytes"
                    elif kl!=kr:row["first_differing_frame"]=pos+common;row["first_difference_kind"]="frame_missing_left" if kl<kr else "frame_missing_right"
                    else:raise ReviewError("unexpected_chunk_comparison_state")
                    if first is None:first=row["first_differing_frame"];kind=row["first_difference_kind"]
                chunks.append(row);pos+=chunk_frames
    except (wave.Error,EOFError,OSError,ValueError,OverflowError) as e:raise ReviewError("invalid_or_unsupported_wave") from e
    differing=sum(not x["equal"] for x in chunks)
    exact=(ln==rn and differing==0)
    report=dict(status="complete" if exact else "review",reason="exact_pcm_match" if exact else "frame_count_mismatch" if ln!=rn else "pcm_byte_mismatch",
                format_match=True,shape_match=ln==rn,frame_count_match=ln==rn,format_differences=[],left=lm,right=rm,
                chunk_frames=chunk_frames,chunk_count=len(chunks),differing_chunk_count=differing,
                first_differing_frame=first,first_difference_kind=kind,
                first_differing_frame_seconds=None if first is None else round(first/lr,8),
                left_full_pcm_sha256=sha_l.hexdigest(),right_full_pcm_sha256=sha_r.hexdigest(),chunks=chunks,
                limits="exact frame-byte comparison from frame zero; ignores WAV container headers, metadata, and declared speaker positions; no lag search, timing alignment or correction")
    return (0 if exact else 1),report

def review(root,left_relative,right_relative,chunk_frames):
    validate_chunk(chunk_frames)
    with open_wav(root,left_relative) as left,open_wav(root,right_relative) as right:
        return compare(left,right,chunk_frames)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",required=True);p.add_argument("--left",required=True);p.add_argument("--right",required=True)
    p.add_argument("--chunk-frames",required=True,type=int);a=p.parse_args()
    try:code,r=review(a.root,a.left,a.right,a.chunk_frames)
    except ReviewError as e:code,r=2,dict(status="invalid_or_unavailable",reason=str(e))
    print(json.dumps(r,allow_nan=False,separators=(",",":")));return code
if __name__=="__main__":sys.exit(main())
