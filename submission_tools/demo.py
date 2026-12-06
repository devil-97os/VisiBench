"""CPU-only judge entrypoint. Each invocation creates a new diagnostic task package."""
import argparse
import hashlib
import json
import os
import random
import sys
import time
import uuid
from tempfile import TemporaryDirectory
from shutil import copyfile
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from PIL import Image
from dataset_factory.config import GenerationConfig
from dataset_factory.pipeline import generate
from dataset_factory.qa.dataset import generate_questions, validate_questions, read_lines
from dataset_factory.validator import validate_dataset

def save(path,obj):
    path.write_text(json.dumps(obj,indent=2,ensure_ascii=False,allow_nan=False)+"\n",encoding="utf-8")

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def fingerprint(path):
    return hashlib.sha256((sha(path/"visuals/manifest.jsonl")+sha(path/"qa/questions.jsonl")).encode()).hexdigest()

def validate(path):
    path=path.resolve()
    if any(p.is_symlink() for p in path.rglob("*")): raise ValueError("Unexpected symbolic link")
    if json.loads((path/"qa/qa_config.json").read_text())["source"]!="../visuals":raise ValueError("Unexpected QA source")
    errors=validate_dataset(path/"visuals")
    if errors:raise ValueError(str(errors[:3]))
    # The underlying persistent registry uses a lock file. Verify a private copy so
    # the supplied task package can be mounted read-only.
    with TemporaryDirectory() as tmp:
        registry=Path(tmp)/"registry.json"
        copyfile(path/"registry.json",registry)
        verified=validate_questions(path/"qa",registry_file=registry)
    ids=[r["sample_id"] for r in read_lines(path/"qa/questions.jsonl")]
    if not ids or len(ids)!=len(set(ids)):raise ValueError("Invalid task identity")
    if (path/"summary.json").exists():
        summary=json.loads((path/"summary.json").read_text())
        if summary["fingerprint"]!=fingerprint(path) or summary["verified"]!=verified:raise ValueError("Package fingerprint or count mismatch")
    return verified

def preview(path,seed):
    rows=list(read_lines(path/"qa/questions.jsonl"))
    rng=random.Random(seed)
    rng.shuffle(rows)
    chosen={}
    for r in rows:chosen.setdefault(r["image_sha256"],r)
    # Freeze a random order within each visual type, then take two per type.
    selected=[r for kind in ("bar","line","pie","table") for r in
              [row for row in chosen.values() if row["visual_type"]==kind][:2]]
    sheet=Image.new("RGB",(1000,300*((len(selected)+1)//2)),"white")
    for i,r in enumerate(selected):
        x,y=i%2*500,i//2*300
        with Image.open(path/"qa"/r["question_image_path"]) as im:
            im.thumbnail((492,292))
            sheet.paste(im,(x+(500-im.width)//2,y+(300-im.height)//2))
    sheet.save(path/"task_preview.png")
    save(path/"preview_selection.json",dict(seed=seed,selection="up to two distinct images per type in seeded shuffled order",sample_ids=[r["sample_id"] for r in selected]))

def demo(output,count,seed,per_image=3,visual_type="mixed",difficulty=None,version="2.0"):
    if not 1<=per_image<=6: raise ValueError("Questions per image must be between 1 and 6")
    if version!="2.0" and difficulty: raise ValueError("Difficulty presets require V2 images")
    if not 4<=count<=200:raise ValueError("Image count must be between 4 and 200")
    start=time.perf_counter()
    run_id = "demo-" + uuid.uuid4().hex[:12]
    target = output.resolve() / run_id
    path = target.with_name("." + run_id + ".partial")
    path.mkdir(parents=True)
    os.environ["VISIBENCH_QA_REGISTRY"]=str(path/"registry.json")
    cfg=GenerationConfig(count=count,seed=seed,generator_version=version,visual_type=visual_type,split="diagnostic",difficulty="mixed",
                         submission_layout=True,annotations=True,output=str(path/"visuals"),max_attempts=10,resolution=(768,512))
    result=generate(cfg)
    if result["generated"]!=count:raise ValueError("Requested image count was not reached")
    f=path/"visuals/generation_config.json"
    conf=json.loads(f.read_text());conf["output"]="visuals";save(f,conf)
    report=generate_questions(path/"visuals",path/"qa",seed=seed+1,per_image=per_image,preset=(difficulty or "balanced") if version=="2.0" else None,chat=True)
    verified=validate(path)
    preview(path,seed+2)
    summary=dict(run=run_id,mode="offline CPU generation",generator_version=version,seed=seed,
                 images=count,verified=verified,visual_types=result["by_visual_type"],question_counts=report["distributions"],
                 question_shortfall=report["shortfall"],generation_rejections=result["rejected"],
                 fingerprint=fingerprint(path),seconds_before_archive=time.perf_counter()-start)
    if sys.platform.startswith("linux"):
        import resource
        summary["process_peak_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    save(path/"summary.json",summary)
    (path/"summary.md").write_text(f"# Verified task package\n\n{count} images and {verified['validated']} independently verified questions. Seed {seed}.\n\nFingerprint `{summary['fingerprint']}`.\n",encoding="utf-8")
    with ZipFile(path/"tasks.zip","x",ZIP_DEFLATED) as z:
        for f in sorted(path.rglob("*")):
            if f.is_file() and f.suffix not in (".zip",".lock"):z.write(f,f.relative_to(path))
    path.rename(target)
    return summary

def main():
    p=argparse.ArgumentParser()
    sub=p.add_subparsers(dest="action",required=True)
    new=sub.add_parser("demo")
    new.add_argument("--output",type=Path,default=Path("output"))
    new.add_argument("--preset",choices=["smoke","standard","repro"],default="smoke")
    new.add_argument("--questions-per-image",type=int,default=3)
    new.add_argument("--visual-type",choices=("mixed","bar","line","pie","table"),default="mixed")
    new.add_argument("--difficulty-preset",choices=("beginner","balanced","advanced"))
    new.add_argument("--generator-version",choices=("0.1.2","2.0"),default="2.0")
    new.add_argument("--count",type=int)
    new.add_argument("--seed",type=int,default=620061)
    sub.add_parser("history",help="Print recorded findings for their original diagnostic tasks")
    sub.add_parser("health",help="Check local rendering and the packaged historical report")
    check=sub.add_parser("validate")
    check.add_argument("package",type=Path)
    a=p.parse_args()
    if a.action in ("health","history"):
        report=Path(__file__).resolve().parents[1]/"submission/model_evaluation/findings.md"
        text=report.read_text(encoding="utf-8")
        print(text if a.action=="history" else "Core imports and packaged findings OK")
        return
    result=validate(a.package) if a.action=="validate" else demo(a.output,a.count if a.count is not None else (8 if a.preset=="smoke" else 40),a.seed,a.questions_per_image,a.visual_type,a.difficulty_preset,a.generator_version)
    print(json.dumps(result,ensure_ascii=True))
if __name__=="__main__":main()

