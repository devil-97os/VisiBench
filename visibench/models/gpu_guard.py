"""A nonblocking, process-scoped GPU lease shared by local adapters and trainers."""
from functools import wraps
from visibench.common import ROOT
from visibench.evaluation.storage import shared_lock


def exclusive_gpu(cls):
    load, unload = cls.load, cls.unload

    @wraps(load)
    def acquire(self):
        if getattr(self, "_gpu_lease", None):
            raise RuntimeError("Model is already loaded")
        directory = ROOT / "interactive" / "gpu"
        directory.mkdir(parents=True, exist_ok=True)
        lease = shared_lock(directory)
        try:
            lease.__enter__()
        except OSError:
            raise RuntimeError("GPU busy with another local VisiBench job") from None
        try:
            result = load(self)
        except BaseException:
            lease.__exit__(None, None, None)
            raise
        self._gpu_lease = lease
        return result

    @wraps(unload)
    def release(self):
        try:
            return unload(self)
        finally:
            lease = getattr(self, "_gpu_lease", None)
            if lease:
                lease.__exit__(None, None, None)
                self._gpu_lease = None

    cls.load, cls.unload = acquire, release
    return cls

