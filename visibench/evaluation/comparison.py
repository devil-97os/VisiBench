"""Paired diagnostic comparisons with explicit invalid and failure transitions."""
from collections import Counter
from statistics import mean
from visibench.common import records
from .metrics import VALID
from .runner import load_run, validate_log
from .storage import atomic, digest, lock, output_guard, read, spreadsheet, write


def completed(out):
    m=load_run(out)
    if not m["finished_at"] or digest(out/"predictions.jsonl")!=m["predictions_sha256"]:
        raise ValueError("comparison requires a completed run with intact predictions")
    validate_log(out,m)
    rows=records(out/"predictions.jsonl")
    by_id={r["sample_id"]:r for r in rows}
    if len(by_id)!=len(rows) or set(by_id)!={p["sample_id"] for p in m["protocol"]["panel"]}:
        raise ValueError("completed panel mismatch")
    return m,by_id


def paired(base, adapted):
    n=len(base)
    before=sum(r["correct"] for r in base)
    after=sum(r["correct"] for r in adapted)
    pairs=list(zip(base,adapted,strict=True))
    latencies=[b["latency_seconds"]-a["latency_seconds"] for a,b in pairs
               if a["latency_seconds"] is not None and b["latency_seconds"] is not None]
    transitions=Counter(f"{a['status']} -> {b['status']}" for a,b in pairs)
    return dict(count=n,base_correct=before,adapted_correct=after,base_accuracy=before/n,
                adapted_accuracy=after/n,change_pp=100*(after-before)/n,
                relative_change=(after-before)/before if before else None,
                incorrect_to_correct=transitions["incorrect -> correct"],correct_to_incorrect=transitions["correct -> incorrect"],
                both_correct=transitions["correct -> correct"],both_incorrect=transitions["incorrect -> incorrect"],
                transitions=dict(transitions),invalid_transitions={k:v for k,v in transitions.items()
                if any(s not in VALID for s in k.split(" -> "))},
                latency_pair_count=len(latencies),mean_latency_change=mean(latencies) if latencies else None,
                low_support=n<10)


def compare(base,adapted,out):
    a,x=completed(base)
    b,y=completed(adapted)
    for m in (a,b):
        output_guard(out,m["protocol"]["dataset_path"])
    if a["scorer_version"]!=b["scorer_version"] or x.keys()!=y.keys():
        raise ValueError("incompatible scorer version or sample IDs")
    p,q=a["protocol"],b["protocol"]
    if p["dataset_fingerprint"]!=q["dataset_fingerprint"]:
        raise ValueError("different dataset fingerprints")
    samples=[]
    keys=("image_id","image_sha256","question","answer","answer_type","answer_unit",
          "rounding_precision","applied_tolerance","tolerance_policy","question_category")
    for sid,r in x.items():
        s=y[sid]
        if any(r[k]!=s[k] for k in keys):
            raise ValueError(f"paired source or scoring policy mismatch: {sid}")
        samples.append(dict(sample_id=sid,question=r["question"],ground_truth=r["answer"],category=r["question_category"],
               base_response=r["raw_response"],adapted_response=s["raw_response"],base_status=r["status"],
               adapted_status=s["status"],base_latency=r["latency_seconds"],adapted_latency=s["latency_seconds"]))
    def group(ids):
        return paired([x[i] for i in ids],[y[i] for i in ids])
    categories={k:group([i for i in x if x[i]["question_category"]==k]) for k in sorted({r["question_category"] for r in x.values()})}
    result=dict(base_id=a["experiment_id"],adapted_id=b["experiment_id"],summary=group(list(x)),
                same_prompt=p["prompt"]==q["prompt"],same_generation=p["generation"]==q["generation"],
                same_processor=p["processor"]==q["processor"],same_seed=p["selection"]["seed"]==q["selection"]["seed"],
                categories=categories)
    g=result["summary"]
    report=["# Paired diagnostic comparison","",f"Base {g['base_correct']}/{g['count']}. Adapted {g['adapted_correct']}/{g['count']}. "
            f"Change {g['change_pp']:+.2f} percentage points.","","| Category | Count | Base correct | Adapted correct | Change (pp) |",
            "| --- | ---: | ---: | ---: | ---: |"]
    report.extend(f"| {k} | {v['count']} | {v['base_correct']} | {v['adapted_correct']} | {v['change_pp']:+.2f} |" for k,v in categories.items())
    report.extend(["","All denominators include invalid responses and inference failures. Groups under ten have low support.",
                   "This panel measures diagnostic behavior. Generalization requires independent evaluation."])
    exists=out.exists()
    out.mkdir(parents=True,exist_ok=True)
    with lock(out):
        if exists or (out/"comparison.json").exists():
            prior=read(out/"comparison.json")
            if any(prior[k]!=result[k] for k in ("base_id","adapted_id")):
                raise ValueError("output belongs to a different comparison")
        spreadsheet(out/"per_sample_comparison.csv",samples)
        spreadsheet(out/"category_comparison.csv",[dict(category=k,**v) for k,v in categories.items()])
        atomic(out/"report.md","\n".join(report)+"\n")
        write(out/"comparison.json",result)
    return result

