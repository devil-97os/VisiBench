"""Offline paired analysis of complete and quota-limited diagnostic runs."""
from collections import Counter
from itertools import combinations
from pathlib import Path
from .cloud_run import BASE, EXP
from .comparison import completed
from .metrics import breakdown,summarize,VALID
from .panel import select
from .scoring import VERSION
from .storage import read,write,digest,spreadsheet,atomic
from visibench.common import records

RUNS={"SmolVLM base":BASE,"SmolVLM adapted":EXP/"diagnostic_adapted","Qwen local":EXP/"ollama_qwen_assessment/full",
      "Gemini":EXP/"gemini_diagnostic","Groq":EXP/"groq_diagnostic"}


def load_compatible(path,base,reference):
    m=read(path/"experiment.json")
    if "protocol" in m:
        m,rows=completed(path)
        protocol=m["protocol"]
    else:
        protocol=m
        if digest(path/"predictions.jsonl")!=m["predictions_sha256"]: raise ValueError("prediction checksum")
        data=records(path/"predictions.jsonl")
        rows={r["sample_id"]:r for r in data}
        if len(rows)!=len(data): raise ValueError("duplicate sample")
    if m["scorer_version"]!=VERSION or any(protocol[k]!=base[k] for k in ("panel","dataset_fingerprint")):
        raise ValueError("incompatible panel or scorer")
    if list(rows)!=list(reference)[:len(rows)]: raise ValueError("unexpected sample schedule")
    for i,r in rows.items():
        if any(r[k]!=reference[i][k] for k in ("question","image_sha256","answer","answer_type","answer_unit","rounding_precision","applied_tolerance","tolerance_policy")):
            raise ValueError("incompatible answer policy")
    return rows


def analyze(out=None,runs=None):
    out=Path(out or EXP/"multimodel_comparison")
    from .storage import output_guard
    output_guard(out,BASE)
    out.mkdir(exist_ok=True,parents=True)
    m,ref=completed(BASE)
    runs=runs or RUNS
    data={}
    rejected={}
    for name,path in runs.items():
        try: data[name]=load_compatible(Path(path),m["protocol"],ref)
        except (OSError,ValueError,KeyError) as exc: rejected[name]=type(exc).__name__+": "+str(exc)
    write(out/"incompatible.json",rejected)
    shared=set.intersection(*(set(r) for r in data.values())) if data else set()
    n=next((n for n in (100,60,40) if n<=len(shared)),len(shared))
    subset=select({k:v for k,v in ref.items() if k in shared},{"seed":42,"count":n}) if n else []
    write(out/"common_subset.json",subset)
    boards=[]
    groups={axis:[] for axis in ("question_category","visual_type","question_difficulty")}
    for scope,ids in (("full",list(ref)),("common",subset)):
        if not ids: continue
        for name,rows in data.items():
            if not set(ids)<=rows.keys(): continue
            selected=[rows[i] for i in ids]
            boards.append(dict(scope=scope,model=name,**summarize(selected)))
            for axis,results in breakdown(selected).items():
                if axis in groups:
                    groups[axis].extend(dict(scope=scope,model=name,group=k,**v) for k,v in results.items())
    boards.sort(key=lambda b:(b["scope"],-b["overall_accuracy"],b["model"]))
    write(out/"leaderboard.json",boards)
    spreadsheet(out/"leaderboard.csv",boards)
    for axis,file in zip(groups,("category","visual_type","difficulty")):
        spreadsheet(out/(file+"_comparison.csv"),groups[axis])
    matrix=[dict(sample_id=i,**{name:rows[i]["status"] if i in rows else "deferred" for name,rows in data.items()}) for i in ref]
    spreadsheet(out/"correctness_matrix.csv",matrix)
    agreements=[]
    for a,b in combinations(data,2):
        ids=set(data[a])&set(data[b])
        valid=[i for i in ids if data[a][i]["status"] in VALID and data[b][i]["status"] in VALID]
        agreements.append(dict(first=a,second=b,count=len(ids),same_correctness=sum(data[a][i]["correct"]==data[b][i]["correct"] for i in ids),
             both_valid=len(valid),same_parsed_value=sum(data[a][i]["parsed_answer"]["value"]==data[b][i]["parsed_answer"]["value"] for i in valid)))
    write(out/"agreement.json",agreements)
    cases=[]
    for i in subset:
        correct=[name for name,r in data.items() if r[i]["correct"]]
        cases.append(dict(sample_id=i,question=ref[i]["question"],truth=ref[i]["answer"],correct_models=correct,
             invalid_models=[k for k,r in data.items() if r[i]["status"] not in VALID],
             responses={k:r[i]["raw_response"] for k,r in data.items()}))
    write(out/"capability_gaps.json",cases)
    targets=[]
    for combined,g in breakdown(list(ref.values()))["visual_type+question_category"].items():
        kind,cat=combined.split(" / ")
        ids=[i for i in ref if ref[i]["visual_type"]==kind and ref[i]["question_category"]==cat]
        failures=[i for i in ids if not ref[i]["correct"]]
        if not failures: continue
        targets.append(dict(target_visual_type=kind,target_reasoning_category=cat,failures=len(failures),support=len(ids),
             priority="high" if len(failures)>=5 and g["overall_accuracy"]<.5 else "exploratory",
             validity_rate=g["validity_rate"],example=failures[0],explanation=f"{len(failures)} missed of {len(ids)}. Use fresh synthetic supervision."))
    write(out/"training_recommendations.json",targets)
    report=["# Diagnostic model comparison","","| Panel | Model | Correct | Scheduled | Mean latency (s) |","|---|---|---:|---:|---:|"]
    report.extend(f"| {b['scope']} | {b['model']} | {b['correct']} | {b['count']} | {b['latency_mean']:.2f} |" for b in boards)
    atomic(out/"model_comparison_report.md","\n".join(report)+"\n")
    gap=["# Observed capability gaps","",f"{len(subset)} shared questions selected by strata and seed. Provider outputs are evaluation-only.",""]
    gap+=["| Category | Model | Correct | Shared questions | Invalid |","|---|---|---:|---:|---:|"]
    for g in groups["question_category"]:
        if g["scope"]=="common":
            gap.append(f"| {g['group']} | {g['model']} | {g['correct']} | {g['count']} | {g['invalid']} |")
    for title,pred in [("All correct",lambda c:len(c)==len(data)),("All missed",lambda c:not c),
        ("A cloud model correct; all local models missed",lambda c:bool(c) and set(c)<={"Gemini","Groq"}),
        ("A local model correct; both cloud models missed",lambda c:bool(c) and not set(c)&{"Gemini","Groq"})]:
        hits=[r for r in cases if pred(r["correct_models"])]
        gap.append(f"- {title}: {len(hits)}/{len(cases)}. Examples: "+", ".join(r["sample_id"] for r in hits[:3]))
    atomic(out/"capability_gap_report.md","\n".join(gap)+"\n")
    for name,rows in data.items():
        target=out/name.replace(" ","_")
        target.mkdir(exist_ok=True)
        values=list(rows.values())
        write(target/"breakdowns.json",breakdown(values))
        source=Path(runs[name])
        stats=read(source/"metrics.json")
        usage=read(source/"api_usage.json") if (source/"api_usage.json").exists() else {"input_tokens_reported":None,"output_tokens_reported":None,"provider_cost_inr":0}
        info=read(source/"experiment.json")
        write(target/"summary.json",dict(model=name,config=info.get("protocol",info),metrics=stats,usage=usage))
        lines=[f"# {name}","",f"{len(values)}/100 completed. {sum(r['correct'] for r in values)} correct. See summary.json for configuration, latency and usage.",""]
        for correct in (True,False):
            for r in [x for x in values if x["correct"]==correct][:2]:
                public=dict(zip(ref,records(BASE/"inference_inputs.jsonl"),strict=True))
                image=(Path(m["protocol"]["dataset_path"])/public[r["sample_id"]]["image"]).resolve()
                lines.append(f"- [{r['sample_id']}]({image.as_posix()}) {r['question']} Response {r['raw_response']!r}; key {r['answer']!r}. {r['reason']}.")
        atomic(target/"report.md","\n".join(lines)+"\n")
    return boards

