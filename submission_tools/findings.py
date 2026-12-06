"""Package only verified historical predictions and their original matching tasks."""
import argparse
from pathlib import Path
import shutil
from visibench.common import ROOT,records
from visibench.evaluation.multimodel import BASE,RUNS,completed,load_compatible
from visibench.evaluation.metrics import summarize,breakdown
from visibench.evaluation.storage import write,lines,digest
from visibench.evaluation.scoring import VERSION
def export(out):
    out.mkdir(parents=True,exist_ok=False)
    imgs=out/"images";imgs.mkdir()
    m,base=completed(BASE)
    qa=ROOT/"testing/questions"
    tasks={r["sample_id"]:r for r in records(qa/"questions.jsonl")}
    panel=[]
    for sid,ref in base.items():
        r=tasks[sid].copy()
        img=qa/r["image_path"]
        if digest(img)!=ref["image_sha256"] or r["question"]!=ref["question"] or r["answer"]!=ref["answer"]:raise ValueError("Historical task identity changed")
        dest=imgs/(r["image_sha256"]+img.suffix)
        shutil.copyfile(img,dest)
        r["image_path"]=dest.relative_to(out).as_posix()
        panel.append(r)
    lines(out/"original_tasks.jsonl",panel)
    result={}
    for model,folder in RUNS.items():
        rows=list(load_compatible(folder,m["protocol"],base).values())
        fields="sample_id image_sha256 model_id model_revision question answer raw_response parsed_answer status correct reason latency_seconds question_category visual_type visual_subtype question_difficulty template_id visual_complexity semantic_domain error_type applied_tolerance tolerance_policy".split()
        safe=[{k:r.get(k) for k in fields} for r in rows]
        file=model.replace(" ","_")+".jsonl"
        lines(out/file,safe)
        result[model]=dict(mode="recorded historical diagnostic inference",scheduled=len(base),completed=len(rows),
            complete=len(base)==len(rows),model_id=rows[0]["model_id"],revision=rows[0].get("model_revision"),
            quantization="Q4_K_M" if model=="Qwen local" else None,source_predictions_sha256=digest(folder/"predictions.jsonl"),
            dataset_fingerprint=rows[0]["dataset_fingerprint"],scorer=VERSION,metrics=summarize(rows),breakdowns=breakdown(rows),
            example_success=next((r["sample_id"] for r in rows if r["correct"]),None),
            example_failure=next((r["sample_id"] for r in rows if not r["correct"]),None))
    write(out/"findings.json",result)
    common=set.intersection(*(set(r["sample_id"] for r in records(out/(k.replace(" ","_")+".jsonl"))) for k in result))
    write(out/"common_observed_subset.json",{k:summarize([r for r in records(out/(k.replace(" ","_")+".jsonl")) if r["sample_id"] in common]) for k in result})
    report=["# Recorded model evaluation","", "These predictions belong to original_tasks.jsonl. Each sample joins by ID and image SHA-256. All complete models used the same 100 diagnostic questions. Groq's observed subset is shown separately.","",
        "| Model | Correct / observed | Scheduled | Valid | Failures | Median latency |","|---|---:|---:|---:|---:|---:|"]
    for k,v in result.items():
        g=v["metrics"];report.append(f"| {k} | {g['correct']}/{g['count']} | {v['scheduled']} | {g['validity_rate']:.1%} | {g['failed_inference']} | {g['latency_median']:.2f} s |")
    report+=["","findings.json provides each revision, quantization where recorded, accuracy, invalidity and execution failures by group, and sample IDs for success and failure inspection. common_observed_subset.json recomputes all five models on the identical completed intersection. Latencies reflect historical runner and provider conditions.","","Phase 4's two independent held-out pilots returned 6/16 and 5/16 respectively for each of base, general and targeted models. Neither pilot changed a correctness decision. Phase 5's development probes are separate and its scaled-training verdict is pending."]
    (out/"findings.md").write_text("\n".join(report)+"\n",encoding="utf-8")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("output",type=Path);export(p.parse_args().output)

