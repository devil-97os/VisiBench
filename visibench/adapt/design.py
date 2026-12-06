"""Prepare and freeze independent paired-pilot datasets before any model is loaded."""
import argparse
import random
from collections import Counter
from pathlib import Path
from visibench.common import ROOT, records, REV
from visibench.evaluation.storage import digest, write, read, lines
from .capabilities import analyze

HOME = ROOT/"adaptation"
ROLES = {"general":"train","targeted":"train","validation":"validation","heldout":"benchmark"}
LEVELS = ["easy","medium","hard"]


def select(rows, n, role, focus, rng, previous, mixture):
    pool = list(rows)
    rng.shuffle(pool)
    counts = {k:Counter() for k in ("visual_type","template_id","question_difficulty","question_category")}
    selected = []
    used = set()
    target_n = round(n*mixture[0])
    hard_n = round(n*mixture[2])
    schedule = (["challenge"]*hard_n + ["target"]*target_n + ["general"]*(n-target_n-hard_n)
                if role=="targeted" else ["general"]*n)
    for kind in schedule:
        eligible = [r for r in pool if r["image_sha256"] not in used and
                    (kind!="target" or r["question_category"] in focus) and
                    (kind!="challenge" or r["question_difficulty"]=="hard")]
        if not eligible: raise ValueError("Insufficient independent candidates for "+kind)
        def penalty(r):
            return (4*counts["visual_type"][r["visual_type"]] +
                    2*counts["question_difficulty"][r["question_difficulty"]] +
                    2*counts["template_id"][r["template_id"]] + counts["question_category"][r["question_category"]] +
                    (0.1*previous[r["template_id"]] if kind=="target" else 0))
        row = min(eligible,key=penalty)
        used.add(row["image_sha256"])
        selected.append(dict(**row,mixture_component=kind))
        for k in counts: counts[k][row[k]]+=1
    selected.sort(key=lambda r:LEVELS.index(r["question_difficulty"]))
    return selected


def prepare(path, seed, focus=None, mixture=(.6,.25,.15), *, sizes=None):
    from dataset_factory.config import GenerationConfig
    from dataset_factory.pipeline import generate
    from dataset_factory.qa.dataset import generate_questions, validate_questions
    from .prepare import independent
    path.mkdir(parents=True,exist_ok=False)
    analysis=analyze()
    focus=focus or analysis["ranked"][:2]
    if not focus or set(focus)-set(analysis["ranked"]): raise ValueError("Unsupported training focus")
    if len(mixture)!=3 or min(mixture)<0 or abs(sum(mixture)-1)>1e-8: raise ValueError("Invalid mixture")
    sources={"diagnostic":records(ROOT/"testing/dataset/audit_index.jsonl"),
             "v2 diagnostic":records(ROOT/"testing/v2_audit/dataset/manifest.jsonl")}
    for p in (ROOT/"datasets/benchmark").rglob("manifest.jsonl"): sources[str(p)]=records(p)
    for old_split in ("train","validation"):
        prior=ROOT/"experiments/smoke_test/data"/old_split/"manifest.jsonl"
        if prior.is_file(): sources["smoke "+old_split]=records(prior)
    history=ROOT/"experiments/smoke_test/data/train_qa/questions.jsonl"
    previous=Counter(r["template_id"] for r in records(history))
    design=dict(seed=seed, model_revision=REV, focus=focus, mixture=mixture,
                diagnosis=analysis["groups"]["question_category"],diagnostic_manifest=digest(ROOT/"testing/questions/questions.jsonl"),
                diagnostic_predictions=digest(ROOT/"experiments/diagnostic_base/predictions.jsonl"),
                steps=5,accumulation=4,optimizer_seed=731,max_new_tokens=24,sets={})
    for i,(role,split) in enumerate(ROLES.items()):
        root=path/role
        root.mkdir()
        src,qa=root/"images",root/"qa"
        n=(sizes or {"general":20,"targeted":20,"validation":8,"heldout":16})[role]
        s=seed+100*i
        cfg=GenerationConfig(count=(n+n//3+8 if sizes else 2*n+8),workers=2 if sizes else 1,split=split,seed=s,output=str(src),difficulty="mixed",
            resolution=(768,512),annotations=True,generator_version="2.0",max_attempts=10)
        generate(cfg)
        generate_questions(src,qa,seed=s+1,per_image=4,preset="balanced",chat=True)
        validate_questions(qa)
        sources[role]=records(src/"manifest.jsonl")
        chosen=select(records(qa/"questions.jsonl"),n,role,focus,random.Random(s+2),previous,mixture)
        lines(qa/"panel.jsonl",chosen)
        design["sets"][role]=dict(count=n,split=split,seed=s,panel=digest(qa/"panel.jsonl"),
            images=digest(src/"manifest.jsonl"),composition={k:dict(Counter(r[k] for r in chosen))
            for k in ("question_category","visual_type","question_difficulty","mixture_component")})
    independent(sources)
    write(path/"protocol.json",design)
    write(path/"freeze.json",dict(protocol=digest(path/"protocol.json")))
    return design


def panel(path,role):
    protocol=read(path/"protocol.json")
    qa=path/role/"qa"
    spec=protocol["sets"][role]
    if digest(path/"protocol.json")!=read(path/"freeze.json")["protocol"] or digest(qa/"panel.jsonl")!=spec["panel"]:
        raise ValueError("Frozen protocol or panel changed")
    rows=records(qa/"panel.jsonl")
    if len(rows)!=spec["count"] or len({r["image_sha256"] for r in rows})!=len(rows):
        raise ValueError("Count or image uniqueness mismatch")
    for r in rows:
        if not (qa/r["image_path"]).resolve().is_relative_to((path/role/"images/images").resolve()):
            raise ValueError("Image outside frozen split")
        if r["split"]!=ROLES[role] or digest(qa/r["image_path"])!=r["image_sha256"]:
            raise ValueError("Split or image identity mismatch")
    return qa,rows


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    p.add_argument("--seed",type=int,default=547801)
    p.add_argument("--focus",nargs="+")
    p.add_argument("--targeted",type=int,default=60)
    p.add_argument("--challenge",type=int,default=15)
    a=p.parse_args()
    try:
        prepare(a.output,a.seed,a.focus,(a.targeted/100,(100-a.targeted-a.challenge)/100,a.challenge/100))
    except Exception as exc:
        if a.output.is_dir() and not (a.output/"freeze.json").exists():
            write(a.output/"error.json",dict(reason=str(exc)))
        raise

