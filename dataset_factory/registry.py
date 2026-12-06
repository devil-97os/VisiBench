"""Manifest-backed cross-run duplicate index."""
import json
from pathlib import Path
from .validator import equivalent_fingerprint

class Registry:
    def __init__(self, output):
        self.output=Path(output); self.output.mkdir(parents=True,exist_ok=True)
        self.data_fp=set(); self.image_hash=set(); self.equivalent=set()
        for mf in self.output.parent.rglob("manifest.jsonl"):
            if mf.parent==self.output: continue
            try:
                for line in mf.read_text(encoding="utf-8").splitlines():
                    r=json.loads(line); self.data_fp.add(r.get("content_fingerprint")); self.image_hash.add(r.get("image_sha256"))
                    if "categories" in r and "series" in r:
                        self.equivalent.add(equivalent_fingerprint(r["categories"], r["series"]))
            except (OSError, ValueError, TypeError, AttributeError, IndexError): continue

    def contains(self, fp, image_hash=None, equivalent=None):
        return (fp in self.data_fp or (image_hash is not None and image_hash in self.image_hash)
                or (equivalent is not None and equivalent in self.equivalent))

    def add(self, fp, image_hash, equivalent=None):
        self.data_fp.add(fp)
        self.image_hash.add(image_hash)
        if equivalent is not None:
            self.equivalent.add(equivalent)
