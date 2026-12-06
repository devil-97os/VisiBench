"""Run an isolated training job or evaluate three locked configurations."""
import argparse
import os
import platform
import time
from itertools import combinations
from math import comb
from pathlib import Path
from visibench.common import CACHE, REV, records
from visibench.evaluation.storage import append, digest, journal, lock, now, read, write
from .design import panel


def fit(root, arm, out, steps=None, *, lr=1e-4, seed=731):
    if arm not in ("general","targeted"): raise ValueError("Training requires a training split")
    if not (CACHE/"model.safetensors").exists(): raise FileNotFoundError("Local checkpoint unavailable")
    os.environ["HF_HUB_OFFLINE"]="1"
    protocol=read(root/"protocol.json")
    budget=protocol["steps"] if steps is None else steps
    if budget not in (1,protocol["steps"]): raise ValueError("Unknown training preset")
    if not 1e-5<=lr<=3e-4 or not 0<=seed<2**31: raise ValueError("Invalid learning rate or optimizer seed")
    out.mkdir(parents=True,exist_ok=False)
    lease_dir=out/"worker.lock"
    lease_dir.mkdir()
    with lock(lease_dir):
        _optimize(root,arm,out,protocol,budget,lr,seed)


def _optimize(root,arm,out,protocol,budget,lr,seed):
    stamp=time.monotonic()
    status=out/"status.json"
    write(status,dict(state="running",started=now(),pid=os.getpid(),steps=budget,arm=arm))
    try:
        import torch
        from .smoke_train import train
        from visibench.models.adapter import SmolVLM
        data={}
        for split,role in (("train",arm),("validation","validation")):
            folder,rows=panel(root,role)
            data[split]=(folder,[{"image":r["image_path"],"messages":[{"role":"user","content":[{"type":"image"},
                {"type":"text","text":r["question"]}]},{"role":"assistant","content":r["display_answer"]}]} for r in rows])
        import transformers, peft
        write(out/"experiment.json",dict(id=out.name,design=root.name,arm=arm,protocol=digest(root/"protocol.json"),
            train=protocol["sets"][arm]["panel"],validation=protocol["sets"]["validation"]["panel"],revision=REV,
            gpu=torch.cuda.get_device_name(),torch=str(torch.__version__),cuda=torch.version.cuda,python=platform.python_version(),
            transformers=transformers.__version__,peft=peft.__version__,started=now()))
        engine=SmolVLM().load()
        try:
            result=train(engine,output=out.resolve(),datasets=data,settings={"steps":budget,"lr":lr,"seed":seed},curriculum=True)
        finally: engine.unload()
        result["weights_sha256"]=digest(out/"adapter/adapter_model.safetensors")
        write(out/"verification.json",result)
        write(status,dict(state="completed",steps=budget,arm=arm,elapsed=time.monotonic()-stamp))
    except BaseException as exc:
        write(status,dict(state="cancelled" if isinstance(exc,InterruptedError) else "failed",arm=arm,error=str(exc)))
        raise


def paired(left,right):
    fields=("sample_id","question","answer","image_sha256","template_id")
    if len({r["image_sha256"] for r in left})!=len(left): raise ValueError("Expected one paired observation per image")
    if len(left)!=len(right) or not left or any(any(a[k]!=b[k] for k in fields) for a,b in zip(left,right)):
        raise ValueError("Unpaired task or ground truth")
    gain=sum(not a["correct"] and b["correct"] for a,b in zip(left,right))
    loss=sum(a["correct"] and not b["correct"] for a,b in zip(left,right))
    d=gain+loss
    p=min(1.,2*sum(comb(d,k) for k in range(min(gain,loss)+1))/2**d)
    base=sum(r["correct"] for r in left)
    return dict(n=len(left),gained=gain,lost=loss,change_pp=100*(gain-loss)/len(left),
                relative_percent=100*(gain-loss)/base if base else None,exact_mcnemar_p=p)


def evaluate(root):
    from visibench.models.adapter import SmolVLM, INSTRUCTION
    from visibench.evaluation.scoring import score, VERSION
    from .capabilities import summary
    os.environ["HF_HUB_OFFLINE"]="1"
    qa,rows=panel(root,"heldout")
    spec=read(root/"protocol.json")
    out=root/"comparison"
    decision=root/"selection/decision.json"
    selected_lr=read(decision)["selected_lr"] if decision.exists() else None
    adapters={}
    comparable=None
    for arm in ("general","targeted"):
        run=root/"runs"/arm
        config=read(run/"training_config.json")
        settings={k:config[k] for k in ("steps","accumulation","lr","seed","rank","alpha","dropout","batch_size",
                    "optimizer","gradient_checkpointing","dtype","model","revision","target_modules","processor")}
        if selected_lr is not None and config["lr"]!=selected_lr: raise ValueError("Arm differs from validation-selected rate")
        if comparable is not None and comparable!=settings: raise ValueError("Training configurations differ")
        comparable=settings
        if (config["steps"]!=spec["steps"] or read(run/"experiment.json")["protocol"]!=digest(root/"protocol.json")
            or digest(run/"adapter/adapter_model.safetensors")!=read(run/"verification.json")["weights_sha256"]):
            raise ValueError("Adapter provenance mismatch")
        adapters[arm]=run/"adapter"
    out.mkdir(exist_ok=True)
    with lock(out):
        config=dict(panel=spec["sets"]["heldout"]["panel"],revision=REV,neutral_instruction=INSTRUCTION,scorer=VERSION,
                    max_new_tokens=spec["max_new_tokens"],greedy=True,adapters={k:digest(v/"adapter_model.safetensors") for k,v in adapters.items()})
        if decision.exists(): config["validation_selection"]=digest(decision)
        if (out/"evaluation.json").exists() and read(out/"evaluation.json")!=config: raise ValueError("Evaluation settings changed")
        write(out/"evaluation.json",config)
        predictions={}
        for arm in ("base","general","targeted"):
            path=out/(arm+".jsonl")
            existing=journal(path,repair=True)
            if [r["sample_id"] for r in existing]!=[r["sample_id"] for r in rows[:len(existing)]]: raise ValueError("Journal mismatch")
            for saved,source in zip(existing,rows):
                if any(saved[k]!=source[k] for k in source) or any(saved[k]!=v for k,v in score(source,saved["raw_response"]).items()):
                    raise ValueError("Saved prediction or ground truth changed")
            if len(existing)<len(rows):
                engine=SmolVLM(adapters.get(arm),max_new_tokens=config["max_new_tokens"]).load()
                try:
                    for r in rows[len(existing):]:
                        pred=engine.predict(qa/r["image_path"],r["question"])
                        append(path,{**r,**pred,**score(r,pred["raw_response"])})
                finally: engine.unload()
            predictions[arm]=records(path)
        result={"models":{},"pairs":{}}
        for arm,items in predictions.items():
            result["models"][arm]=dict(overall=summary(items),groups={
                k:{v:summary([r for r in items if r[k]==v]) for v in sorted({r[k] for r in items})}
                for k in ("visual_type","question_category","question_difficulty")})
        for a,b in combinations(predictions,2):
            result["pairs"][a+" to "+b]=paired(predictions[a],predictions[b])
        write(out/"results.json",result)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path)
    p.add_argument("action",choices=["general","targeted","evaluate"])
    p.add_argument("--output",type=Path)
    p.add_argument("--steps",type=int)
    p.add_argument("--lr",type=float,default=1e-4)
    p.add_argument("--seed",type=int,default=731)
    args=p.parse_args()
    if args.action=="evaluate": evaluate(args.root)
    else: fit(args.root,args.action,args.output or args.root/"runs"/args.action,args.steps,lr=args.lr,seed=args.seed)

