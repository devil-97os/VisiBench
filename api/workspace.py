"""Local interactive artifacts and trusted source resolution."""
import os
import re
import secrets
import sys
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from visibench.common import ROOT, records
from visibench.evaluation.storage import read, write

HOME = ROOT/"interactive"
DIAG = ROOT/"testing/questions"
ML = ROOT/".venv-ml"/("Scripts/python.exe" if os.name=="nt" else "bin/python")
if os.environ.get("VISIBENCH_ML_PYTHON"):
    ML = Path(os.environ["VISIBENCH_ML_PYTHON"])


def folder(kind, uid):
    if kind not in ("datasets","runs","uploads") or not re.fullmatch(r"[a-f0-9]{32}",uid):
        raise ValueError("Invalid identifier")
    base=HOME/kind
    path=base/uid
    if not path.resolve().is_relative_to(base.resolve()):
        raise ValueError("Invalid location")
    return path


def create(kind):
    path=folder(kind,secrets.token_hex(16))
    path.mkdir(parents=True)
    return path


def state(path,status,stage,**extra):
    write(path/"status.json",dict(id=path.name,status=status,stage=stage,**extra))


def tasks(source):
    qa=DIAG if source=="diagnostic" else folder("datasets",source)/"questions"
    if source!="diagnostic" and read(qa.parent/"status.json")["status"]!="completed":
        raise ValueError("Dataset is not ready")
    rows=records(qa/"questions.jsonl")
    split="diagnostic" if source=="diagnostic" else "interactive"
    if any(r["split"]!=split for r in rows): raise ValueError("Unexpected data split")
    return qa,rows


def task(source,sid):
    qa,rows=tasks(source)
    row=next((r for r in rows if r["sample_id"]==sid),None)
    if row is None: raise ValueError("Unknown task")
    path=(qa/row["image_path"]).resolve()
    if not path.is_relative_to((qa.parent/"dataset").resolve()): raise ValueError("Invalid image")
    from visibench.evaluation.storage import digest
    if digest(path)!=row["image_sha256"]: raise ValueError("Image verification failed")
    return row,path


def image_and_truth(req):
    if req.get("upload"):
        path=folder("uploads",req["upload"])/"image.png"
        if not path.is_file(): raise ValueError("Upload missing")
        return path,req["question"],None
    row,path=task(req["source"],req["sample"])
    if req.get("question") is not None:
        from .custom_question import resolve
        qa,rows=tasks(req["source"])
        return path,req["question"],resolve(req["question"],row,path,qa,rows)
    return path,row["question"],row


def generate(path):
    from dataset_factory.config import GenerationConfig,SIZES
    from dataset_factory.pipeline import generate as render
    from dataset_factory.qa.dataset import generate_questions,validate_questions
    from dataset_factory.validator import validate_dataset
    c=read(path/"input.json")
    dataset,qa=path/"dataset",path/"questions"
    cfg=GenerationConfig(generator_version=c["version"],visual_type=c["visual"],difficulty=c["complexity"],
        split="interactive",seed=c["seed"],domain=c["domain"],styles=c["style"],count=c["count"],
        resolution=SIZES[c["resolution"]],output=str(dataset),max_attempts=8)
    state(path,"running","Rendering images")
    result=render(cfg)
    if result["generated"]!=c["count"] or validate_dataset(dataset): raise ValueError("Image validation failed")
    config=read(dataset/"generation_config.json")
    config["output"]="dataset"
    write(dataset/"generation_config.json",config)
    state(path,"running","Generating verified questions")
    filters={}
    if c["difficulty"]!="balanced": filters["question_difficulty"]=[c["difficulty"]]
    if c["category"]!="any": filters["question_category"]=[c["category"]]
    report=generate_questions(dataset,qa,seed=c["seed"],per_image=c["per_image"],filters=filters,chat=True,
        targets={"question_difficulty":c["distribution"]} if c.get("distribution") else None,
        preset=c["preset"] if c["version"]=="2.0" else None)
    state(path,"running","Checking answers against the rendered images")
    checked=validate_questions(qa)
    if not checked["validated"]: raise ValueError("No eligible questions for these settings")
    write(path/"dataset.json",dict(id=path.name,usage="interactive",settings=c,verified=checked,requested=c["count"]*c["per_image"],
          distributions=report["distributions"],rejected_candidates=report["rejected_candidates"]))
    with ZipFile(path/"dataset.zip","w",ZIP_DEFLATED) as z:
        for base in (dataset,qa):
            for file in sorted(base.rglob("*")):
                if file.is_file(): z.write(file,file.relative_to(path).as_posix())
        z.write(path/"dataset.json","dataset.json")
    state(path,"completed","Verified",images=result["generated"],questions=checked["validated"],requested=c["count"]*c["per_image"])

