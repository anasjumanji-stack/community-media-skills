"""Create one explicit new local output without following symlinks or clobbering."""
import os
from pathlib import Path
from pcm_io import _root_fd,ReviewError

def validate_output(relative,suffix):
    s=os.fspath(relative);p=Path(s)
    if p.is_absolute() or not p.parts or p.suffix.lower()!=suffix or "\\" in s or ":" in s or any(x in ("",".","..") or x.startswith(".") for x in p.parts):
        raise ReviewError("invalid_relative_output_path")
    return p

def open_new_output(root,relative,suffix):
    p=validate_output(relative,suffix);parent=_root_fd(root);fd=None
    try:
        for part in p.parts[:-1]:
            new=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=parent);os.close(parent);parent=new
        # O_EXCL + O_CREAT makes the no-clobber check atomic; mode allows caller access only.
        fd=os.open(p.parts[-1],os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=parent)
        return os.fdopen(fd,"w+b")
    except (OSError,ValueError) as e:
        if fd is not None:os.close(fd)
        raise ReviewError("new_output_unavailable_or_already_exists") from e
    finally:os.close(parent)
