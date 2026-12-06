"""Schedule verified samples, isolate model inputs, journal responses, and rescore offline."""
import importlib.metadata as metadata
import math
import platform
import time
import uuid
from pathlib import Path

from visibench.common import CACHE, EXP, REV, records
from visibench.models.adapter import Input, SmolVLM
from visibench.models.ollama import CLI_MODEL, OllamaVision
from .metrics import AXES, breakdown, summarize
from .panel import dataset, select, validate_source
from .scoring import VERSION, score
from .storage import append, atomic, digest, fingerprint, journal, lines, lock, now, output_guard, read, spreadsheet, write


def adapter_info(path):
    if not path:
        return None
    folder=Path(path).resolve()
    return dict(path=str(folder),sha256=digest(folder/"adapter_model.safetensors"),
                config_sha256=digest(folder/"adapter_config.json"))


def input_row(folder, row, config):
    mode = config.get("image_mode", "raw")
    if mode == "raw":
        return row
    if mode != "question" or not row.get("question_image_path"):
        raise ValueError("Question image unavailable for this task")
    path = (folder / row["question_image_path"]).resolve()
    if path.parent != folder.resolve() / "question_images" or digest(path) != row["question_image_sha256"]:
        raise ValueError("Question image checksum or location mismatch")
    return dict(row, source_image_sha256=row["image_sha256"], image_path=row["question_image_path"],
                image_sha256=row["question_image_sha256"])


def manifest(folder, index, ids, config, info, environment, origin):
    panel=[]
    for sid in ids:
        row=input_row(folder,index[sid],config)
        panel.append({k:row[k] for k in ("sample_id","image_id","image_sha256","question","source_image_sha256") if k in row})
    checksum=digest(folder/"questions.jsonl")
    return dict(dataset_path=str(folder),dataset_manifest_sha256=checksum,
                dataset_fingerprint=fingerprint([checksum,digest(folder/"inference.jsonl")]),
                panel=panel,selection=config,model_id=info["model"],model_revision=info["revision"],
                adapter=adapter_info(config["adapter"]),processor=info["processor"],image_seq_len=info["image_seq_len"],
                context=info["context"],prompt={"instruction":info["neutral_instruction"],
                "template":info.get("template","official multimodal user message + assistant generation prompt"),
                "template_sha256":info.get("template_sha256") or digest(CACHE/"chat_template.json")},
                generation=dict(max_new_tokens=info["max_new_tokens"],num_beams=config["num_beams"],
                                do_sample=info["do_sample"],batch_size=config["batch_size"]),
                environment=environment,origin=origin)


def initialize(out, spec):
    write(out/"experiment.json",dict(experiment_id=uuid.uuid4().hex,started_at=now(),finished_at=None,
          protocol=spec,protocol_sha256=fingerprint(spec),scorer_version=VERSION))
    lines(out/"inference_inputs.jsonl",({"image":str(Path(spec["dataset_path"])/row["image_path"]),
                                        "question":row["question"]} for row in selected_rows(spec)))


def selected_rows(spec):
    index=dataset(Path(spec["dataset_path"]))
    return [input_row(Path(spec["dataset_path"]),index[p["sample_id"]],spec.get("selection",{})) for p in spec["panel"]]


def load_run(out):
    m=read(out/"experiment.json")
    if fingerprint(m["protocol"])!=m["protocol_sha256"]:
        raise ValueError("experiment protocol fingerprint mismatch")
    return m


def validate_log(out, m, repair=False):
    rows=journal(out/"raw_predictions.jsonl",repair=repair)
    order=[p["sample_id"] for p in m["protocol"]["panel"]]
    if [r["sample_id"] for r in rows]!=order[:len(rows)] or any(
        r["protocol_sha256"]!=m["protocol_sha256"] for r in rows):
        raise ValueError("foreign, duplicated or out-of-order raw prediction")
    if m["finished_at"] and (len(rows)!=len(order) or digest(out/"raw_predictions.jsonl")!=m["raw_sha256"]):
        raise ValueError("completed raw predictions changed")
    return rows


def infer(engine, items):
    """Inputs contain exactly image and question. Isolate failures within a failed batch."""
    start=time.perf_counter()
    try:
        results=engine.predict_batch(items)
        if len(results)!=len(items):
            raise RuntimeError("adapter returned unexpected batch length")
        for r in results:
            if not isinstance(r["raw_response"],str) or not math.isfinite(r["latency_seconds"]) or r["latency_seconds"]<0:
                raise ValueError("adapter returned malformed output")
        return [dict(raw_response=r["raw_response"],latency_seconds=r["latency_seconds"],error=None,
                     error_type=None,inference_seconds=r["latency_seconds"]/len(items)) for r in results]
    except Exception as exc:
        elapsed=time.perf_counter()-start
        failure=f"{type(exc).__name__}: {exc}"
        timeout=isinstance(exc,TimeoutError)
    # Leave the exception handler first so failed GPU batch tensors can be released.
    if len(items)>1:
        retries=[infer(engine,[item])[0] for item in items]
        for r in retries:
            r["batch_error"]=failure
            r["inference_seconds"]+=elapsed/len(items)
        return retries
    return [dict(raw_response=None,latency_seconds=elapsed,inference_seconds=elapsed,
                 error=failure,error_type="timeout" if timeout else "inference_failure")]


def finish(out):
    m=load_run(out)
    spec=m["protocol"]
    raw=validate_log(out,m)
    folder=Path(spec["dataset_path"])
    if fingerprint([digest(folder/"questions.jsonl"),digest(folder/"inference.jsonl")])!=spec["dataset_fingerprint"]:
        raise ValueError("dataset fingerprint changed")
    source=selected_rows(spec)
    scored=[]
    for entry,r,p in zip(raw,source,spec["panel"],strict=True):
        if any(p[k]!=r[k] for k in p):
            raise ValueError("scheduled image or question changed")
        scored.append(dict(experiment_id=m["experiment_id"],model_id=spec["model_id"],model_revision=spec["model_revision"],
               adapter=spec["adapter"],dataset_fingerprint=spec["dataset_fingerprint"],
               **{k:r[k] for k in ("sample_id","image_id","image_sha256","question","answer","answer_type","answer_unit",*AXES)},
               **{k:v for k,v in entry.items() if k not in {"sample_id","protocol_sha256"}},
               **score(r,entry["raw_response"],entry["error"],entry["error_type"])))
    metrics=summarize(scored)
    groups=breakdown(scored)
    lines(out/"predictions.jsonl",scored)
    spreadsheet(out/"predictions.csv",scored)
    write(out/"metrics.json",metrics)
    write(out/"breakdowns.json",groups)
    report=["# Diagnostic evaluation","",f"{spec['model_id']}, revision `{spec['model_revision']}`.",
            "",f"{metrics['correct']} correct out of {metrics['count']} scheduled ({metrics['overall_accuracy']:.1%}).",
            f"Incorrect parsed answers {metrics['incorrect']}. Invalid responses {metrics['invalid']}. Failed requests {metrics['failed_inference']}.",
            "", "| Question category | Samples | Correct | Overall accuracy | Support < 10 |",
            "| --- | ---: | ---: | ---: | --- |"]
    for key,g in groups["question_category"].items():
        report.append(f"| {key} | {g['count']} | {g['correct']} | {g['overall_accuracy']:.1%} | {g['low_support']} |")
    report+=["","All seven breakdowns and visual type by question category are in breakdowns.json.",
             "Latency statistics in metrics.json are in seconds. P95 uses nearest rank."]
    report.extend(["",f"Valid responses {metrics['validity_rate']:.1%}. Request failures {metrics['failure_rate']:.1%}.",
                   f"Accuracy among parsed responses {metrics['correct']}/{metrics['correct']+metrics['incorrect']}.",
                   f"Total inference time {metrics['inference_seconds']:.3f} seconds across {metrics['latency_count']} timed requests."])
    if metrics["latency_count"]:
        report.append(f"Mean {metrics['latency_mean']:.3f} s, median {metrics['latency_median']:.3f} s, P95 {metrics['latency_p95']:.3f} s.")
    atomic(out/"report.md","\n".join(report)+"\n")
    m.update(finished_at=m["finished_at"] or now(),scored_at=now(),scorer_version=VERSION,
             raw_sha256=digest(out/"raw_predictions.jsonl"),predictions_sha256=digest(out/"predictions.jsonl"))
    write(out/"experiment.json",m)
    return metrics


def rescore(out):
    m=load_run(out)
    output_guard(out, m["protocol"]["dataset_path"])
    with lock(out):
        return finish(out)


def prepare_dir(out,folder,resume=False):
    output_guard(out,folder)
    if not resume:
        out.mkdir(parents=True,exist_ok=False)


def environment():
    import torch
    return dict(python=platform.python_version(),os=platform.platform(),gpu=torch.cuda.get_device_name(),
                cuda=torch.version.cuda,capability=torch.cuda.get_device_capability(),
                packages={k:metadata.version(k) for k in ("torch","transformers","peft","accelerate","pillow","tokenizers")})


def run(out, config, resume=False):
    folder=Path(config["dataset"]).resolve()
    output_guard(out,folder)
    ollama=config["model"]==CLI_MODEL
    if ollama and (config["adapter"] or config["num_beams"]!=1 or config["batch_size"]!=1):
        raise ValueError("Ollama Q4_K_M uses its own weights, batch size 1 and greedy decoding.")
    if ollama:
        engine=OllamaVision(config["max_new_tokens"],config["seed"]).load()
    index=dataset(folder)
    validate_source(folder)
    ids=select(index,config)
    if not ollama:
        import torch
        torch.manual_seed(config["seed"])
        if not (CACHE/"model.safetensors").is_file():
            raise FileNotFoundError("pinned local model cache required")
        engine=SmolVLM(config["adapter"],max_new_tokens=config["max_new_tokens"],num_beams=config["num_beams"]).load()
    try:
        spec=manifest(folder,index,ids,config,engine.get_model_info(),engine.environment if ollama else environment(),"live")
        if ollama:
            spec["generation"]["ollama_options"]=engine.options
        return execute(engine,out,spec,resume)
    finally:
        engine.unload()


def execute(engine,out,spec,resume=False):
    """Evaluate a loaded ModelAdapter using only the public inference export."""
    folder=Path(spec["dataset_path"])
    ids=[p["sample_id"] for p in spec["panel"]]
    rows=selected_rows(spec)
    public={r["sample_id"]:{"image":r["image_path"],"question":r["question"]} for r in rows}
    if any(any(r[k]!=p[k] for k in p) for r,p in zip(rows,spec["panel"],strict=True)):
        raise ValueError("scheduled image or question changed")
    prepare_dir(out,folder,resume)
    with lock(out):
        if resume:
            m=load_run(out)
            if m["protocol_sha256"]!=fingerprint(spec):
                raise ValueError("incompatible resume protocol")
        else:
            initialize(out,spec)
        m=load_run(out)
        done=len(validate_log(out,m,repair=not m["finished_at"]))
        size=spec["generation"]["batch_size"]
        for start in range(done,len(ids),size):
            batch=ids[start:start+size]
            items=[Input(folder/public[s]["image"],public[s]["question"]) for s in batch]
            for sid,result in zip(batch,infer(engine,items),strict=True):
                append(out/"raw_predictions.jsonl",dict(sample_id=sid,protocol_sha256=m["protocol_sha256"],**result))
            if (start+len(batch))%10==0 or start+len(batch)==len(ids):
                print(f"{out.name}: {start+len(batch)}/{len(ids)}",flush=True)
        return finish(out)


def import_smoke(folder,out,adapted):
    label="after" if adapted else "before"
    index=dataset(folder)
    validate_source(folder)
    path=EXP/f"inference_{label}.jsonl"
    old=records(path)
    ids=[r["sample_id"] for r in old]
    if ids!=read(EXP/"training_manifest.json")["diagnostic_ids"] or len(set(ids))!=12:
        raise ValueError("smoke panel mismatch")
    info=read(EXP/f"processor_{label}.json")
    config=dict(adapter=str(EXP/"adapter") if adapted else None,num_beams=1,batch_size=1,seed=None)
    spec=manifest(folder,index,ids,config,info,read(EXP/"environment.json"),"phase3_import")
    if adapted and spec["adapter"]["sha256"] not in (EXP/"feasibility_report.md").read_text(encoding="utf-8").lower():
        raise ValueError("adapter differs from Phase 3 verified checksum")
    spec["source_log_sha256"]=digest(path)
    for r in old:
        q=index[r["sample_id"]]
        if (r["model_revision"],r["image"],r["question"],r["image_sha256"],r["expected_answer"])!=(
                REV,q["image_path"],q["question"],q["image_sha256"],q["display_answer"]):
            raise ValueError("smoke prediction provenance mismatch")
    prepare_dir(out,folder)
    with lock(out):
        initialize(out,spec)
        for r in old:
            append(out/"raw_predictions.jsonl",dict(sample_id=r["sample_id"],protocol_sha256=fingerprint(spec),
                   raw_response=r.get("raw_response"),error=r["error"],error_type="inference_failure" if r["error"] else None,
                   latency_seconds=r.get("latency_seconds"),inference_seconds=r.get("latency_seconds")))
        return finish(out)

