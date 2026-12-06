"""QA generation, split integrity, export and offline revalidation."""
import csv
import json
import os
import random
import tempfile
import time
from collections import Counter, defaultdict
from pathlib import Path

from ..config import SPLITS
from ..validator import equivalent_fingerprint, fingerprint
from .answers import compute
from . import calibration, question_image
from .reference import verify_reference
from .registry import bind
from .templates import REGISTRY, parameters, wording
from .visibility import Ineligible, require, visible

AXES = {"visual_type","visual_subtype","question_category","question_difficulty","semantic_domain"}
VERSION = "1.0"


def export_path(path, directory):
    # Windows cannot express a relative path between different drive letters.
    if path.drive.casefold() != directory.drive.casefold():
        return path.as_posix()
    return Path(os.path.relpath(path,directory)).as_posix()


def read_lines(path):
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            yield json.loads(line)


def write_lines(path, rows):
    with path.open("w",encoding="utf-8",newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row,ensure_ascii=False,allow_nan=False)+"\n")


def seed_for(*parts):
    return int(fingerprint(["visibench-questions",*parts])[:16],16)


def sources(root):
    audit = root/"audit_index.jsonl"
    result={}
    for row in read_lines(audit if audit.is_file() else root/"manifest.jsonl"):
        image=(root/row["image_path"]).resolve()
        metadata=(root/row["metadata_path"]).resolve()
        require(image.is_relative_to(root) and metadata.is_relative_to(root),"invalid source path")
        original=json.loads(metadata.read_text(encoding="utf-8"))
        expected=dict(row)
        if audit.is_file():
            expected["sample_id"]=expected.pop("batch_sample_id")
            for key in ("image_path","metadata_path"):
                expected[key]=original[key]
                require((metadata.parent.parent/original[key]).resolve()==(root/row[key]).resolve(),"audit path mismatch")
        require(original==expected,"source sidecar differs")
        require(row["sample_id"] not in result and row["split"] in SPLITS,"invalid image identity")
        result[row["sample_id"]]=(row,image)
    return result


def identities(r):
    numeric = sorted(tuple(map(float,column)) for column in r["series"].values())
    return (r["image_sha256"],equivalent_fingerprint(r["categories"],r["series"]),fingerprint(numeric))


def split_check(source, root, out):
    owners={}
    def register(keys, split):
        for key in keys:
            require(owners.setdefault(key,split)==split,"source image or equivalent data crosses splits")
    for row,_ in source.values():
        register(identities(row), row["split"])
    # Compare identity only. Benchmark content is never used for template selection.
    dirs={root.parent, out.parent, Path(__file__).resolve().parents[2]/"datasets"}
    for directory in dirs:
        # Shared project datasets may be nested. Other roots only scan sibling datasets.
        paths=(directory.rglob("manifest.jsonl") if directory.name=="datasets" else directory.glob("*/manifest.jsonl"))
        for manifest in paths:
            if manifest.parent==out: continue
            for r in read_lines(manifest):
                if "series" in r and "split" in r:
                    for key in identities(r):
                        require(key not in owners or owners[key]==r["split"],"cross-split image registry conflict")
        ledgers=directory.rglob("qa_sources.jsonl") if directory.name=="datasets" else directory.glob("*/qa_sources.jsonl")
        for ledger in ledgers:
            if ledger.parent==out: continue
            for r in read_lines(ledger):
                for key in r["identities"]:
                    require(key not in owners or owners[key]==r["split"],"cross-split QA registry conflict")


def instance_key(r,t,p):
    return fingerprint([equivalent_fingerprint(r["categories"],r["series"]),t.id,p])


def make_row(r,image,dest,v,t,p,seed,ordinal):
    v2=isinstance(t,calibration.Calibrated)
    require(p in (calibration.choices(t,v) if v2 else parameters(t,v)),"invalid template parameters")
    a=(calibration.binding if v2 else compute)(t,v,p)
    (calibration.check if v2 else verify_reference)(t,v,p,a)
    variant=seed%len(t.forms)
    key=instance_key(r,t,p)
    return dict(sample_id=f"{r['split']}_{r['sample_id']}_q{ordinal:02}",image_id=r["sample_id"],
                schema_version="2.0" if v2 else VERSION,split=r["split"],image_path=export_path(image,dest),
                image_sha256=r["image_sha256"],visual_type=v.kind,visual_subtype=v.subtype,
                semantic_domain=r["semantic_domain"],visual_complexity=r["complexity"],
                question_difficulty=t.level,question_category=t.category,template_id=t.id,
                question=(calibration.submission_phrase if r["style"].get("presentation_revision") else calibration.phrase if v2 else wording)(t,v,p,variant),question_parameters=p,question_seed=seed,
                **({"reasoning_operations":calibration.STEPS.get(t.op,1)} if v2 else {}),
                content_fingerprint=key,**a)


def inference(row):
    return {"image":row["image_path"],"question":row["question"]}


def conversation(row):
    return {"image":row["image_path"],"messages":[{"role":"user","content":[{"type":"image"},
            {"type":"text","text":row["question"]}]},{"role":"assistant","content":row["display_answer"]}]}


def export(stage,rows,chat):
    write_lines(stage/"questions.jsonl",rows)
    write_lines(stage/"inference.jsonl",map(inference,rows))
    if chat: write_lines(stage/"conversations.jsonl",map(conversation,rows))
    with (stage/"inspection.csv").open("w",newline="",encoding="utf-8") as f:
        writer=csv.DictWriter(f,fieldnames=["sample_id","image_path","visual_type","question_category",
                              "question_difficulty","question","display_answer","answer_unit","question_image_path","question_image_sha256"],extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def generate_questions(root,out,*,seed=42,per_image=1,count=None,filters=None,targets=None,overwrite=False,chat=False,preset=None):
    started=time.perf_counter()
    root,out=Path(root).resolve(),Path(out).resolve()
    require(per_image>0 and (count is None or count>0),"counts must be positive")
    require(root!=out and not root.is_relative_to(out) and not out.is_relative_to(root),"output must be separate from source")
    held_out = Path(__file__).resolve().parents[2]/"datasets"/"benchmark"
    require(not out.is_relative_to(held_out),"benchmark source directory protected")
    out.parent.mkdir(parents=True,exist_ok=True)
    if out.exists():
        require(overwrite and (out/"qa_config.json").is_file(),"existing output protected")
        require(all(r["split"]!="benchmark" for r in read_lines(out/"qa_sources.jsonl")),"existing benchmark protected")
        allowed={"qa_config.json","qa_sources.jsonl","questions.jsonl","inference.jsonl","conversations.jsonl","inspection.csv","rejections.jsonl","report.json"}
        owned_images = {question_image.relative_name(r["sample_id"]) for r in read_lines(out/"questions.jsonl") if "question_image_path" in r}
        def owned(p):
            if p.name == "question_images" and p.is_dir() and not p.is_symlink():
                return all(f.is_file() and not f.is_symlink() and f.relative_to(out).as_posix() in owned_images for f in p.iterdir())
            return p.name in allowed and p.is_file()
        require(all(owned(p) for p in out.iterdir()),"output contains unrelated files")
    require(not any((p/"generation_config.json").is_file() and
                    json.loads((p/"generation_config.json").read_text())["split"]=="benchmark"
                    for p in [out,*out.parents]),"benchmark directory protected")
    source=sources(root)
    split_check(source,root,out)
    filters=filters or {}
    targets=targets or {}
    v2=all(r["generator_version"]=="2.0" for r,_ in source.values())
    registry=calibration.TEMPLATES if v2 else REGISTRY
    if v2:
        preset=preset or "balanced"
        weights=dict(zip(("easy","medium","hard"),calibration.PRESETS[preset]))
        if filters.get("question_difficulty"):
            weights={k:w for k,w in weights.items() if k in filters["question_difficulty"]}
        targets={"question_difficulty":weights,**targets}
    elif preset: raise ValueError("Difficulty presets require V2 images")
    require(set(targets)<=AXES and all(isinstance(m,dict) and m and all(isinstance(w,(int,float)) and
            0<=w<float("inf") for w in m.values()) and sum(m.values())>0 for m in targets.values()),"invalid distribution weights")
    rejected=Counter()
    events=[]
    def reject(id,op,reason,parameters=None):
        rejected[reason]+=1
        events.append({"image_id":id,"template":op,"reason":reason,"parameters":parameters})
    views={}
    pools={}
    source_fields={"visual_type":"visual_type","visual_subtype":"subtype","semantic_domain":"semantic_domain"}
    for id,(r,image) in source.items():
        if any(r[k] not in filters[a] for a,k in source_fields.items() if a in filters): continue
        try:
            v=visible(r,image)
        except Ineligible as e:
            if "hash mismatch" in str(e) and "source" in str(e): raise
            reject(id,None,str(e))
            continue
        views[id]=v
        rng=random.Random(seed_for(seed,r["split"],id))
        pool=[]
        for t in registry.values():
            if any(value not in filters[axis] for axis,value in (("question_category",t.category),("question_difficulty",t.level)) if axis in filters): continue
            dims=dict(visual_type=v.kind,visual_subtype=v.subtype,semantic_domain=r["semantic_domain"],
                      question_difficulty=t.level,question_category=t.category)
            if any(weights.get(dims[axis],0)==0 for axis,weights in targets.items()): continue
            if not t.supports(v): continue
            choices=list((calibration.choices if v2 else parameters)(t,v))
            rng.shuffle(choices)
            accepted=0
            for p in choices[:max(32,per_image*4)]:
                try: (calibration.binding if v2 else compute)(t,v,p)
                except Ineligible as e:
                    reject(id,t.id,str(e),p)
                    continue
                pool.append((t,p,dims,rng.random()))
                accepted+=1
                if accepted>=per_image: break
        if pool: pools[id]=pool
    requested=count if count is not None else per_image*sum(all(r[k] in filters[a] for a,k in source_fields.items() if a in filters) for r,_ in source.values())
    weights={"visual_type":{k:1 for k in {r["visual_type"] for r,_ in source.values()}},
             "question_category":{t.category:1 for t in REGISTRY.values()},**targets}
    capacity={axis:Counter() for axis in targets}
    for pool in pools.values():
        for axis in targets:
            available=Counter(dims[axis] for _,_,dims,_ in pool)
            capacity[axis].update({key:min(n,per_image) for key,n in available.items()})
    seen=set()
    used=defaultdict(set)
    per=Counter()
    dist={axis:Counter() for axis in AXES}
    rows=[]
    while pools and len(rows)<requested:
        best=None
        for id,pool in pools.items():
            for i,(t,p,dims,noise) in enumerate(pool):
                score=sum(w.get(dims[axis],0)/sum(w.values())/(1+dist[axis][dims[axis]]) for axis,w in weights.items())
                target_priority=sum((requested*w[dims[axis]]/sum(w.values())-dist[axis][dims[axis]])/
                                    max(1,requested*w[dims[axis]]/sum(w.values())) for axis,w in targets.items())
                rank=(target_priority,-per[id],t.op not in used[id],score,noise)
                if best is None or rank>best[0]: best=(rank,id,i)
        _,id,i=best
        t,p,dims,_=pools[id].pop(i)
        if not pools[id]: del pools[id]
        r,image=source[id]
        key=instance_key(r,t,p)
        if key in seen:
            reject(id,t.id,"duplicate instance",p)
            continue
        qseed=seed_for(seed,r["split"],id,t.id,p)
        row=make_row(r,image,out,views[id],t,p,qseed,per[id]+1)
        seen.add(key)
        used[id].add(t.op)
        per[id]+=1
        rows.append(row)
        for axis,val in dims.items(): dist[axis][val]+=1
        if per[id]>=per_image: pools.pop(id,None)
    report=dict(requested=requested,accepted=len(rows),source_images=len(source),images_with_questions=len(per),
                distributions=dist,rejections=rejected,rejected_candidates=sum(rejected.values()),target_weights=targets,
                eligible_capacity_by_target=capacity,
                shortfall=requested-len(rows),shortfall_reason="bounded eligible instances exhausted" if len(rows)<requested else None)
    report["target_deviations"]={axis:{k:round(dist[axis][k]-requested*w/sum(m.values()),2) for k,w in m.items()} for axis,m in targets.items()}
    report["quota_notes"]=[]
    for axis,m in targets.items():
        for key,weight in m.items():
            desired=requested*weight/sum(m.values())
            if dist[axis][key]+.5<desired:
                reason="insufficient eligible instances" if capacity[axis][key]<desired else "competing targets, uniqueness and per-image limits"
                report["quota_notes"].append(f"{axis}={key}: {reason}")
    with tempfile.TemporaryDirectory(dir=out.parent) as directory:
        stage=Path(directory)/"ready"
        stage.mkdir()
        for row in rows:
            row.update(question_image.fields(stage,source[row["image_id"]][1],row["sample_id"],row["question"],write=True))
        export(stage,rows,chat)
        write_lines(stage/"rejections.jsonl",events)
        ledger=[{"image_id":id,"split":source[id][0]["split"],"identities":identities(source[id][0])} for id in per]
        write_lines(stage/"qa_sources.jsonl",ledger)
        config=dict(question_image_version=question_image.VERSION,schema_version=VERSION,source=export_path(root,out),seed=seed,per_image=per_image,chat=chat,
                    count=count,filters=filters,targets=targets)
        if v2: config.update(schema_version="2.0",preset=preset)
        (stage/"qa_config.json").write_text(json.dumps(config,indent=2),encoding="utf-8")
        bind(ledger,write=True)
        elapsed=time.perf_counter()-started
        report.update(seconds=elapsed,questions_per_second=len(rows)/elapsed)
        (stage/"report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
        backup=Path(directory)/"previous"
        if out.exists(): out.rename(backup)
        try: stage.rename(out)
        except BaseException:
            if backup.exists(): backup.rename(out)
            raise
    return report


def validate_questions(folder, *, registry_file=None):
    out=Path(folder).resolve()
    config=json.loads((out/"qa_config.json").read_text())
    root=(out/config["source"]).resolve()
    source=sources(root)
    split_check(source,root,out)
    rows=list(read_lines(out/"questions.jsonl"))
    views={}
    counts=Counter()
    seen=set()
    for row in rows:
        id=row["image_id"]
        r,image=source[id]
        if id not in views: views[id]=visible(r,image)
        registry=calibration.TEMPLATES if r["generator_version"]=="2.0" else REGISTRY
        t=next((t for t in registry.values() if t.id==row["template_id"]),None)
        require(t is not None,"unknown template")
        p=row["question_parameters"]
        counts[id]+=1
        require(counts[id]<=config["per_image"],"per-image limit exceeded")
        qseed=seed_for(config["seed"],r["split"],id,t.id,p)
        expected=make_row(r,image,out,views[id],t,p,qseed,counts[id])
        require(row["sample_id"] == expected["sample_id"], "unexpected question identity or order")
        if "question_image_version" in config:
            require(config["question_image_version"] == question_image.VERSION,"unknown question image version")
            expected.update(question_image.fields(out,image,expected["sample_id"],expected["question"]))
        require(json.dumps(row,sort_keys=True)==json.dumps(expected,sort_keys=True),"question record differs from verified instance")
        require(row["content_fingerprint"] not in seen,"duplicate instance")
        seen.add(row["content_fingerprint"])
    require(list(read_lines(out/"inference.jsonl"))==list(map(inference,rows)),"inference export mismatch")
    ledger=[{"image_id":id,"split":source[id][0]["split"],"identities":list(identities(source[id][0]))} for id in counts]
    require(list(read_lines(out/"qa_sources.jsonl"))==ledger,"source ledger mismatch")
    bind(ledger,write=False,path=registry_file)
    with (out/"inspection.csv").open(encoding="utf-8",newline="") as f:
        reader=csv.DictReader(f)
        fields=reader.fieldnames
        require(list(reader)==[{k:str(row[k]) if row[k] is not None else "" for k in fields} for row in rows],
                "inspection export mismatch")
    if config["chat"]:
        require(list(read_lines(out/"conversations.jsonl"))==list(map(conversation,rows)),"conversation export mismatch")
    report=json.loads((out/"report.json").read_text())
    require(report["accepted"]==len(rows) and report["images_with_questions"]==len(counts),"report count mismatch")
    return {"validated":len(rows),"images":len(counts)}

