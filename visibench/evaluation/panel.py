"""Read-only validation and answer-independent, stratified diagnostic scheduling."""
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path
from visibench.common import ROOT, records
from .storage import digest, fingerprint


def validate_source(folder):
    # Renderer replay belongs to the original dataset environment (including its fonts).
    local=ROOT/".venv"/("Scripts/python.exe" if os.name=="nt" else "bin/python")
    python=local if local.is_file() else sys.executable
    subprocess.run([str(python),"-m","dataset_factory.cli","validate-questions","--input",str(folder)],
                   cwd=ROOT,check=True)


def dataset(folder):
    rows=records(folder/"questions.jsonl")
    inputs=records(folder/"inference.jsonl")
    hashes={}
    index={}
    for r, public in zip(rows,inputs,strict=True):
        sid=r["sample_id"]
        if sid in index or r["split"]!="diagnostic":
            raise ValueError("expected unique diagnostic question IDs")
        if public!={"image":r["image_path"],"question":r["question"]}:
            raise ValueError("inference export differs from the verified question")
        path=(folder/public["image"]).resolve()
        if path not in hashes:
            hashes[path]=digest(path)
        if hashes[path]!=r["image_sha256"]:
            raise ValueError(f"image checksum mismatch: {sid}")
        index[sid]=r
    return index


def select(index, config):
    filters={"visual_type":config.get("visual_type"),"question_category":config.get("category"),
             "question_difficulty":config.get("difficulty")}
    excluded=set(config.get("exclude_images",[]))
    pool=[r for r in index.values() if r["image_sha256"] not in excluded and
          all(not vals or r[k] in vals for k,vals in filters.items())]
    limit=config.get("count")
    if not pool or (limit is not None and not 1<=limit<=len(pool)):
        raise ValueError(f"requested count infeasible for {len(pool)} eligible questions")
    pool.sort(key=lambda r:fingerprint([config["seed"],r["sample_id"]]))
    if limit is None:
        return [r["sample_id"] for r in pool]
    used=set()
    types,categories,difficulties=Counter(),Counter(),Counter()
    ids=[]
    while len(ids)<limit:
        # Stable seeded tie-breaks. Prefer a new image before reusing any.
        best=min(range(len(pool)),key=lambda i:(
            pool[i]["image_sha256"] in used, types[pool[i]["visual_type"]],
            categories[pool[i]["question_category"]],difficulties[pool[i]["question_difficulty"]]))
        r=pool.pop(best)
        used.add(r["image_sha256"])
        types[r["visual_type"]]+=1
        categories[r["question_category"]]+=1
        difficulties[r["question_difficulty"]]+=1
        ids.append(r["sample_id"])
    return ids

