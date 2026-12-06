"""Run the predeclared staged trial. Freeze every selected adapter before scoring any held-out response."""
import argparse
import math
import os
import time
from pathlib import Path
from statistics import mean
from visibench.common import ROOT, REV, records
from visibench.evaluation.storage import write, read, append, digest, lock, journal
from visibench.evaluation.metrics import summarize, breakdown
from visibench.evaluation.scoring import VERSION, score
from visibench.models.adapter import SmolVLM, Input
from .design import panel
from .pilot import paired

STUDY=ROOT/"scaled/stage100"
ARMS=[(name,seed) for seed in (731,732) for name in (("general","targeted","curriculum","worked") if seed==731 else ("general","targeted"))]

def stage(row):
    op=row["template_id"].split("_v2")[0]
    if row["question_category"] in ("extraction","comparison"):return 1
    if row["question_category"]=="multi_step":return 4
    if row["question_category"]=="ratios_percentages":return 3
    return 2

def conversations(rows,worked):
    result=[]
    for r in rows:
        explanation=worked.get(r["sample_id"])
        question=r["question"]+(" Show the calculation and finish with the final answer." if explanation else "")
        result.append(dict(image=r["image_path"],messages=[{"role":"user","content":[{"type":"image"},{"type":"text","text":question}]},
            {"role":"assistant","content":explanation or r["display_answer"]}]))
    return result

def validation(engine,data):
    import torch
    from .smoke_train import batch
    folder,rows=data
    engine.model.eval()
    with torch.inference_mode(),torch.autocast("cuda",dtype=engine.dtype):
        losses=[engine.model(**batch(engine,folder,r)[0],use_cache=False).loss.item() for r in rows]
    if not all(map(math.isfinite,losses)):raise ValueError("Nonfinite validation loss")
    return mean(losses)

def run_training(root):
    import torch
    from .smoke_train import train,saved_equal
    trial=read(root/"trial.json")
    if digest(root/"protocol.json")!=trial["protocol"] or digest(root/"worked.json")!=trial["worked"]:raise ValueError("Trial input changed")
    valdir,vr=panel(root,"validation")
    val=(valdir,conversations(vr,{}))
    if not (root/"base_validation.json").exists():
        engine=SmolVLM().load()
        try:write(root/"base_validation.json",dict(loss=validation(engine,val),revision=REV))
        finally:engine.unload()
    for arm,seed in ARMS:
        name=f"{arm}-{seed}"
        out=root/"runs"/name
        out.mkdir(parents=True,exist_ok=True)
        if (out/"selected.json").exists():continue
        attempt=out/("attempt-"+str(1+len(list(out.glob("attempt-*")))))
        attempt.mkdir()
        train_dir,rows=panel(root,"general" if arm=="general" else "targeted")
        if arm=="curriculum":rows=sorted(rows,key=stage)
        worked=read(root/"worked.json") if arm=="worked" else {}
        train_data=(train_dir,conversations(rows,worked))
        engine=SmolVLM().load()
        history=[]
        def checkpoint(step,e):
            if step not in (5,15,25):return False
            value=validation(e,val)
            path=attempt/str(step)
            e.model.save_pretrained(path,safe_serialization=True,save_embedding_layers=False)
            saved_equal(e.model,path)
            rec=dict(step=step,validation_loss=value,weights=digest(path/"adapter_model.safetensors"))
            append(attempt/"validation.jsonl",rec)
            history.append(rec)
            e.model.train()
            return len(history)>=3 and history[-1]["validation_loss"]>history[-2]["validation_loss"]>history[-3]["validation_loss"]
        try:
            start=time.monotonic()
            report=train(engine,output=attempt,datasets=dict(train=train_data,validation=val),settings=dict(seed=seed,steps=25,lr=trial["lr"]),
                         curriculum=arm=="curriculum",checkpoint=checkpoint)
            report["wall_seconds"]=time.monotonic()-start
            write(attempt/"verification.json",report)
        finally:engine.unload()
        winner=min(history,key=lambda r:(r["validation_loss"],r["step"]))
        write(out/"selected.json",dict(**winner,attempt=attempt.name,seed=seed,arm=arm,
              training_panel=read(root/"protocol.json")["sets"]["general" if arm=="general" else "targeted"]["panel"],
              validation_panel=read(root/"protocol.json")["sets"]["validation"]["panel"],worked_examples=len(worked),
              trial=digest(root/"trial.json")))
    selections={f"{a}-{s}":read(root/"runs"/f"{a}-{s}"/"selected.json") for a,s in ARMS}
    v=read(root/"base_validation.json")["loss"]
    expand=all(selections[f"targeted-{s}"]["validation_loss"]<=.9*v and selections[f"targeted-{s}"]["validation_loss"]<selections[f"general-{s}"]["validation_loss"] for s in (731,732))
    freeze=dict(selections=selections,expansion_gate=expand,revision=REV,scorer=VERSION,max_tokens=24,batch_size=4,
                greedy=True,heldout=read(root/"protocol.json")["sets"]["heldout"]["panel"],trial=digest(root/"trial.json"))
    file=root/"evaluation_freeze.json"
    if file.exists() and read(file)!=freeze:raise ValueError("Final configuration changed")
    if not file.exists():write(file,freeze)

def evaluate(root):
    from .smoke_train import saved_equal
    cfg=read(root/"evaluation_freeze.json")
    folder,rows=panel(root,"heldout")
    if cfg["heldout"]!=digest(folder/"panel.jsonl") or cfg["scorer"]!=VERSION or cfg["trial"]!=digest(root/"trial.json"):raise ValueError("Evaluation configuration mismatch")
    data={}
    output=root/"evaluation"
    output.mkdir(exist_ok=True)
    for name,selection in {"base":None,**cfg["selections"]}.items():
        path=output/(name+".jsonl")
        existing=journal(path,repair=True)
        for r,p in zip(rows,existing,strict=False):
            if any(p[k]!=v for k,v in r.items()) or p["freeze"]!=digest(root/"evaluation_freeze.json"):raise ValueError("Journal identity mismatch")
        if len(existing)%cfg["batch_size"] or len(existing)>len(rows):
            raise ValueError("Incomplete evaluation batch; preserve the journal and recover its last batch")
        adapter=None
        if selection:
            adapter=root/"runs"/name/selection["attempt"]/str(selection["step"])
            if digest(adapter/"adapter_model.safetensors")!=selection["weights"]:raise ValueError("Adapter checksum mismatch")
        if len(existing)<len(rows):
            engine=SmolVLM(adapter,max_new_tokens=cfg["max_tokens"]).load()
            try:
                if adapter:saved_equal(engine.model,adapter)
                for i in range(len(existing),len(rows),cfg["batch_size"]):
                    group=rows[i:i+cfg["batch_size"]]
                    predictions=engine.predict_batch([Input(folder/r["image_path"],r["question"]) for r in group])
                    for r,p in zip(group,predictions,strict=True):
                        append(path,{**r,**p,**score(r,p["raw_response"]), "freeze":digest(root/"evaluation_freeze.json")})
            finally:engine.unload()
        data[name]=records(path)
    comparisons=[("base",a) for a in data if a!="base"]+[(f"general-{s}",f"targeted-{s}") for s in (731,732)]+[("targeted-731",n+"-731") for n in ("worked","curriculum")]
    write(output/"results.json",dict(models={k:dict(overall=summarize(v),groups=breakdown(v)) for k,v in data.items()},
            pairs={a+" to "+b:paired(data[a],data[b]) for a,b in comparisons}))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("action",choices=["train","evaluate"])
    args=p.parse_args()
    os.environ["HF_HUB_OFFLINE"]="1"
    with lock(STUDY):
        (run_training if args.action=="train" else evaluate)(STUDY)

