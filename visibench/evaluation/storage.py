"""Atomic reports and crash-recoverable, append-only inference journals."""
import csv
import hashlib
import io
import json
import os
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile

from visibench.common import ROOT, records


def now():
    return datetime.now(timezone.utc).isoformat()


def digest(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def fingerprint(data):
    return hashlib.sha256(json.dumps(data,sort_keys=True,allow_nan=False).encode()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def atomic(path, text):
    with NamedTemporaryFile(dir=path.parent,mode="w",encoding="utf-8",newline="",delete=False) as f:
        temp=Path(f.name)
        try:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            f.close()
            temp.unlink(missing_ok=True)
            raise
    try:
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def write(path, data):
    atomic(path,json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False)+"\n")


def lines(path, rows):
    atomic(path,"".join(json.dumps(r,ensure_ascii=False,allow_nan=False)+"\n" for r in rows))


def spreadsheet(path, rows):
    buf=io.StringIO(newline="")
    writer=csv.DictWriter(buf,fieldnames=list(rows[0]))
    writer.writeheader()
    for r in rows:
        writer.writerow({k:json.dumps(v,ensure_ascii=False) if isinstance(v,(dict,list)) else v for k,v in r.items()})
    atomic(path,buf.getvalue())


def output_guard(out, dataset=None):
    protected=[ROOT/"datasets"/"benchmark"]
    if dataset:
        protected.append(Path(dataset))
        config=Path(dataset)/"qa_config.json"
        if config.exists():
            protected.append(Path(dataset)/read(config)["source"])
    for p in protected:
        if out.resolve().is_relative_to(p.resolve()) or p.resolve().is_relative_to(out.resolve()):
            raise ValueError("output overlaps a protected dataset directory")


@contextmanager
def lock(out):
    # OS releases the lock even on process termination. Keep a stable lock inode.
    with (out/".evaluation.lock").open("a+b") as f:
        f.seek(0)
        if os.name=="nt":
            import msvcrt
            msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield


@contextmanager
def shared_lock(out):
    """mkdir is atomic on Desktop bind mounts across Windows and Linux lock domains."""
    marker = out / ".visibench-active"
    marker.mkdir()
    try:
        with lock(out):
            yield
    finally:
        marker.rmdir()


def journal(path, repair=False):
    if not path.exists():
        return []
    with path.open("rb+" if repair else "rb") as f:
        while True:
            start=f.tell()
            line=f.readline()
            if not line:
                break
            if not line.endswith(b"\n"):
                if not repair:
                    raise ValueError("incomplete journal tail; resume the experiment")
                f.truncate(start)
                break
    return records(path)


def append(path, row):
    with path.open("ab") as f:
        f.write((json.dumps(row,ensure_ascii=False,allow_nan=False)+"\n").encode())
        f.flush()
        os.fsync(f.fileno())

