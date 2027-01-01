#!/usr/bin/env python3
"""Explicit exact integer PCM selected-frame export to a new verified WAV; no-clobber."""
import argparse,hashlib,json,os,struct,sys,wave
from pcm_io import ReviewError,open_wav,read_meta
from output_new import validate_output,open_new_output
CHUNK=8192
def params(start,end,output,authorized):
    if authorized is not True:raise ReviewError("explicit_exact_range_export_authorization_required")
    if sys.byteorder!="little":raise ReviewError("exact_little_endian_pcm_host_required")
    if type(start) is not int or type(end) is not int or not 0<=start<end<=32_000_000:raise ReviewError("invalid_selected_frame_range")
    validate_output(output,".wav")
def classic_format_guard(handle):
    """Require classic RIFF little-endian PCM, not extensible/layout-bearing or alternate formats."""
    handle.seek(0);header=handle.read(12)
    if len(header)!=12 or header[:4]!=b"RIFF" or header[8:]!=b"WAVE":raise ReviewError("requires_classic_riff_wave")
    handle.seek(0,os.SEEK_END);size=handle.tell();handle.seek(12)
    # Read only chunk headers and format tag, seek over unrelated chunks. Bound count.
    for _ in range(4096):
        pos=handle.tell();hdr=handle.read(8)
        if len(hdr)!=8:break
        kind,n=hdr[:4],struct.unpack("<I",hdr[4:])[0]
        if pos+8+n+(n%2)>size:raise ReviewError("truncated_wave_chunk")
        if kind==b"fmt ":
            if n<16:raise ReviewError("invalid_fmt_chunk")
            tag=handle.read(2)
            if tag!=b"\x01\x00":raise ReviewError("requires_classic_integer_pcm_format_tag")
            handle.seek(0);return
        handle.seek(pos+8+n+(n%2))
    raise ReviewError("classic_pcm_fmt_chunk_not_found")
def digest_range(source,start,end,unit,writer=None):
    source.setpos(start);h=hashlib.sha256();pos=start
    while pos<end:
        n=min(CHUNK,end-pos);raw=source.readframes(n)
        if len(raw)!=n*unit:raise ReviewError("truncated_pcm_data")
        h.update(raw)
        if writer is not None:writer.writeframesraw(raw)
        pos+=n
    return h.hexdigest()
def export(root,relative,start,end,output,authorized):
    params(start,end,output,authorized)
    try:
        with open_wav(root,relative) as handle:
            classic_format_guard(handle)
            with wave.open(handle,"rb") as source:
                ch,w,rate,frames=read_meta(source)
                if end>frames:raise ReviewError("selected_range_outside_wave")
                n=end-start;unit=ch*w
                # Preflight exact bytes before creating an output; no temp or overwrite of user files.
                expected=digest_range(source,start,end,unit)
                with open_new_output(root,output,".wav") as out:
                    try:
                        with wave.open(out,"wb") as target:
                            target.setnchannels(ch);target.setsampwidth(w);target.setframerate(rate)
                            target.setnframes(n);actual=digest_range(source,start,end,unit,target)
                        out.flush();os.fsync(out.fileno())
                        if actual!=expected:raise ReviewError("source_changed_during_export_new_output_may_be_partial")
                        out.seek(0)
                        with wave.open(out,"rb") as verified:
                            vc,vw,vr,vn=read_meta(verified)
                            if (vc,vw,vr,vn)!=(ch,w,rate,n):raise ReviewError("new_output_format_verification_failed")
                            verified_digest=digest_range(verified,0,n,unit)
                        if verified_digest!=expected:raise ReviewError("new_output_pcm_digest_verification_failed")
                    except (OSError,wave.Error,EOFError,ValueError,OverflowError) as e:raise ReviewError("new_output_io_failed_may_be_partial") from e
    except (wave.Error,EOFError,OSError,ValueError,OverflowError) as e:raise ReviewError("invalid_or_unsupported_wave") from e
    return dict(status="complete",output=output,channels=ch,bits_per_sample=w*8,sample_rate_hz=rate,
                input_frames=frames,selected_start_frame=start,selected_end_frame_exclusive=end,output_frames=n,
                duration_seconds=round(n/rate,8),selected_pcm_sha256=expected,verified_output_pcm_sha256=verified_digest,
                exact_pcm_match=True,limits="classic integer PCM selected-frame bytes and numeric format preserved; fresh WAV container without original ancillary metadata; no gain, interpolation, remapping, or rights/perceptual claim")
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--root",required=True);p.add_argument("--wave",required=True);p.add_argument("--start-frame",required=True,type=int);p.add_argument("--end-frame-exclusive",required=True,type=int);p.add_argument("--output",required=True);p.add_argument("--authorize-exact-range-export",required=True,action="store_true");a=p.parse_args()
    try:r=export(a.root,a.wave,a.start_frame,a.end_frame_exclusive,a.output,a.authorize_exact_range_export);code=0
    except ReviewError as e:code,r=2,dict(status="invalid_or_unavailable",reason=str(e))
    print(json.dumps(r,allow_nan=False,separators=(",",":")));return code
if __name__=="__main__":sys.exit(main())
