"""Resumable free-plan evaluation over the sealed diagnostic panel."""
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import time

from visibench.common import ROOT, records
from visibench.models import cloud
from visibench.models.adapter import INSTRUCTION
from .comparison import completed
from .metrics import AXES, summarize, breakdown
from .panel import dataset
from .scoring import VERSION, score
from .storage import atomic, digest, fingerprint, journal, append, shared_lock, now, read, write, spreadsheet, lines

EXP=ROOT/"experiments"
BASE=EXP/"diagnostic_base"
LIMITS={"gemini":(10,120000,110,400000),"groq":(25,8000,110,200000)}


def wait_for_budget(events,cost,limits,clock):
    rpm,tpm,rpd,tpd=limits
    daily=[e for e in events if clock-e["at"]<86400]
    if cost>tpm or len(daily)>=rpd or sum(e["tokens"] for e in daily)+cost>tpd:
        raise cloud.ApiError("budget_deferred")
    minute=[e for e in daily if clock-e["at"]<60]
    if len(minute)>=rpm or sum(e["tokens"] for e in minute)+cost>tpm:
        return max(.05,60.1-(clock-minute[0]["at"]))
    return 0


def fetch(provider,model,revision,image,question,state,limits):
    started=time.perf_counter()
    key=fingerprint([provider,model,revision,digest(image),question,INSTRUCTION,cloud.parameters(provider,model)])
    cached=state/"cache"/(key+".json")
    official=EXP/(provider+"_diagnostic")
    interactive=ROOT/"interactive"/"quota"/provider
    other=interactive if state==official else official if state==interactive else None
    for source in (state,other):
        if source and (source/"cache"/cached.name).exists():
            return dict(read(source/"cache"/cached.name),cache_hit=True,cache_seconds=time.perf_counter()-started)
    ledger=state/"requests.json"
    events=read(ledger) if ledger.exists() else []
    foreign=read(other/"requests.json") if other and (other/"requests.json").exists() else []
    if any(e["status"]=="daily_quota" and time.time()-e["at"]<86400 for e in foreign+events):
        raise cloud.ApiError("daily_quota")
    cost=cloud.estimate(image,question,provider)
    for attempt in range(3):
        while True:
            delay=wait_for_budget(sorted(foreign+events,key=lambda e:e["at"]),cost,limits,time.time())
            if not delay: break
            time.sleep(delay)
        event=dict(at=time.time(),tokens=cost,status="reserved",key=key)
        events.append(event)
        write(ledger,events)
        try:
            result=cloud.predict(provider,model,image,question)
        except cloud.ApiError as exc:
            event["status"]=exc.reason
            write(ledger,events)
            if exc.reason not in {"temporary","network","timeout","rate_limit"} or attempt==2 or exc.delay>90:
                raise
            time.sleep(max(exc.delay,2**(attempt+1)))
            continue
        event.update(status="ok",input_tokens=result["input_tokens"],output_tokens=result["output_tokens"])
        usage=result["provider_response"].get("usageMetadata",result["provider_response"].get("usage",{}))
        event["tokens"]=usage.get("totalTokenCount") or usage.get("total_tokens") or cost
        write(ledger,events)
        write(cached,result)
        return dict(result,cache_hit=False,cache_seconds=0)


def exports(out,m,rows,events,reason):
    metrics=summarize(rows)
    metrics.update(scheduled=len(m["panel"]),completed=len(rows),pending=len(m["panel"])-len(rows))
    if metrics["pending"]:
        metrics["completed_accuracy"]=metrics.pop("overall_accuracy")
        metrics["overall_accuracy"]=None
    write(out/"metrics.json",metrics)
    write(out/"breakdowns.json",breakdown(rows))
    lines(out/"predictions.jsonl",rows)
    if rows: spreadsheet(out/"predictions.csv",rows)
    else: atomic(out/"predictions.csv","sample_id,status,raw_response,correct\n")
    usage=dict(generation_attempts=len(events),statuses=dict(Counter(e["status"] for e in events)),
        input_tokens_reported=sum(e.get("input_tokens") or 0 for e in events),
        output_tokens_reported=sum(e.get("output_tokens") or 0 for e in events),cost_inr=0,
        cost_basis="operator-confirmed free-only account; standard inference without tools")
    write(out/"api_usage.json",usage)
    pending=[p["sample_id"] for p in m["panel"][len(rows):]]
    write(out/"pending.json",dict(reason=reason,sample_ids=pending))
    m.update(completed=len(rows),last_updated=now(),stop_reason=reason,predictions_sha256=digest(out/"predictions.jsonl"))
    write(out/"experiment.json",m)
    report=[f"# {m['model']} diagnostic evaluation","",f"{len(rows)}/100 completed. Correct {metrics['correct']}. Pending {len(pending)}. Stop reason {reason}.",
            f"Scorer {VERSION}. Verified panel {m['dataset_fingerprint']}. {usage['generation_attempts']} generation attempts including controls and retries.",
            "See metrics.json, breakdowns.json and api_usage.json for denominators, timings and usage."]
    atomic(out/"report.md","\n".join(report)+"\n")
    errors=[f"- {r['sample_id']}: {r['raw_response']!r}; expected {r['answer']!r} ({r['reason']})." for r in rows if not r["correct"]]
    atomic(out/"failure_analysis.md","\n".join(["# Observed errors","",*errors])+"\n")


def run(provider,model,free_only,limits):
    if not free_only: raise ValueError("Confirm the key's current free-only plan before generation")
    if model not in cloud.MODELS[provider] or min(limits)<1: raise ValueError("Unsupported model or budget")
    out=EXP/(provider+"_diagnostic")
    out.mkdir(exist_ok=True)
    (out/"cache").mkdir(exist_ok=True)
    base,_=completed(BASE)
    assert base["scorer_version"]==VERSION
    spec=base["protocol"]
    folder=Path(spec["dataset_path"])
    index=dataset(folder)
    if fingerprint([digest(folder/"questions.jsonl"),digest(folder/"inference.jsonl")])!=spec["dataset_fingerprint"]:
        raise ValueError("Diagnostic source changed")
    panel=spec["panel"]
    with shared_lock(out):
        previous=read(out/"experiment.json") if (out/"experiment.json").exists() else {}
        rows=journal(out/"accepted.jsonl",repair=True)
        protocol=dict(provider=provider,model=model,panel=panel,dataset_fingerprint=spec["dataset_fingerprint"],
                      scorer_version=VERSION,prompt=INSTRUCTION,generation=cloud.parameters(provider,model))
        if previous and any(previous[k]!=v for k,v in protocol.items()): raise ValueError("incompatible resume")
        if [r["sample_id"] for r in rows]!=[p["sample_id"] for p in panel[:len(rows)]]: raise ValueError("journal mismatch")
        if len(rows)==len(panel) and previous.get("completed")==len(rows): return
        m=dict(previous or dict(started_at=now()),**protocol,limits=limits)
        reason="complete"
        try:
            models=cloud.discover(provider)
            if model not in models: raise cloud.ApiError("unavailable_model")
            revision=models[model]
            if previous.get("revision",revision)!=revision: raise ValueError("provider revision changed")
            m["revision"]=revision
            write(out/"experiment.json",m)
            def ask(image,question):
                response=fetch(provider,model,revision,image,question,out,limits)
                version=response["returned_version"]
                if m.get("returned_version",version)!=version: raise cloud.ApiError("returned_version_changed")
                m["returned_version"]=version
                return response
            for color in ("red","blue"):
                r=ask(EXP/"ollama_qwen_assessment"/(color+".png"),"What color fills the image?")
                write(out/(color+".json"),r)
                if r["raw_response"].strip(" .!\n").lower()!=color: raise cloud.ApiError("color_control_failed")
            ids=[p["sample_id"] for p in panel]
            sample_ids=[next(i for i in ids if index[i]["visual_type"]==kind) for kind in ("bar","line","pie","table")]
            def evaluate(sid):
                q=index[sid]
                r=ask(folder/q["image_path"],q["question"])
                return dict(**{k:q[k] for k in ("sample_id","image_id","image_sha256","image_path","question","answer","answer_unit","answer_type",*AXES)},
                            model_id=model,model_revision=revision,dataset_fingerprint=spec["dataset_fingerprint"],
                            **r,**score(q,r["raw_response"]))
            lines(out/"sanity.jsonl",[evaluate(sid) for sid in sample_ids])
            for sid in ids[len(rows):]:
                r=evaluate(sid)
                append(out/"accepted.jsonl",r)
                rows.append(r)
                if len(rows)%10==0: print(provider,len(rows),flush=True)
        except cloud.ApiError as exc:
            reason=exc.reason
        finally:
            events=read(out/"requests.json") if (out/"requests.json").exists() else []
            exports(out,m,rows,events,reason if len(rows)==100 or reason!="complete" else "interrupted")
        print(provider,len(rows),reason,flush=True)

