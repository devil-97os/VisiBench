"""Persistent split assignments for QA runs, including outputs outside the project."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from .visibility import require


def registry_path():
    default = Path(__file__).resolve().parents[2] / "datasets" / ".qa_split_registry.json"
    return Path(os.environ.get("VISIBENCH_QA_REGISTRY", default)).resolve()


@contextmanager
def locked(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_suffix(".lock").open("a+b") as lock:
        if os.name == "nt":
            import msvcrt
            if lock.tell() == 0:
                lock.write(b"0")
                lock.flush()
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX)
        # Closing the descriptor releases the process lock, including on failure.
        yield


def bind(rows, *, write, path=None):
    path = registry_path() if path is None else Path(path)
    with locked(path):
        owners = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        changed = False
        for row in rows:
            for key in row["identities"]:
                if key in owners:
                    require(owners[key] == row["split"], "persistent QA registry split conflict")
                else:
                    require(write, "source missing from persistent QA registry")
                    owners[key] = row["split"]
                    changed = True
        if changed:
            with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
                json.dump(owners, stream, sort_keys=True)
            temporary = Path(stream.name)
            try:
                temporary.replace(path)
            finally:
                temporary.unlink(missing_ok=True)

