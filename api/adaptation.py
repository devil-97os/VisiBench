"""Local-only research jobs. Each worker owns its files and the shared model lease."""
import os
import re
import secrets
import subprocess
import sys
import threading
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field
from .studio import Strict, local_only
from .workspace import ML, ROOT
from visibench.adapt.capabilities import analyze, RUNS
from visibench.adapt.design import HOME
from visibench.evaluation.storage import read, write
from visibench.common import records

router=APIRouter(prefix="/api/studio/research",dependencies=[Depends(local_only)])
mutex=threading.Lock()
workers={}


class Design(Strict):
    focus:list[str]=Field(min_length=1,max_length=3)
    targeted:int=Field(60,ge=10,le=75)
    challenge:int=Field(15,ge=0,le=25)


class Training(Strict):
    arm:Literal["general","targeted"]
    preset:Literal["pilot","demo"]="pilot"
    lr:float=Field(1e-4,ge=1e-5,le=3e-4)
    seed:int=Field(731,ge=0,lt=2**31)


def complete_steps(path):
    import json
    if not path.is_file(): return []
    with path.open("rb") as f:
        return [json.loads(line) for line in f if line.endswith(b"\n")]


def directory(uid):
    if not re.fullmatch(r"pilot01|study-[0-9a-f]{12}",uid): raise HTTPException(404,"Unknown study")
    path=HOME/uid
    if not path.is_dir(): raise HTTPException(404,"Unknown study")
    return path


def launch(key,cmd,log):
    with mutex:
        if key in workers and workers[key].poll() is None: raise HTTPException(409,"Job already running")
        log.parent.mkdir(parents=True,exist_ok=True)
        with log.open("ab") as f:
            workers[key]=subprocess.Popen(cmd,cwd=ROOT,stdout=f,stderr=subprocess.STDOUT,
                creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))


@router.get("/runtime")
def runtime():
    packaged = os.environ.get("VISIBENCH_RECORDED_PANEL") == "1"
    if not packaged or os.environ.get("VISIBENCH_FULL_APP")=="1":
        from .ml_runtime import runtime as detect
        device,reason=detect()
        return {"design": (ROOT/"testing/dataset/audit_index.jsonl").is_file(), "training":device=="cuda","reason":reason if device is None else "Training requires a CUDA GPU"}
    return {"design": not packaged, "training": ML.is_file() and not packaged,
            "reason": "The judge application includes recorded predictions and CPU generation. Live training requires the native ML environment." if packaged else "Local ML environment unavailable"}


@router.get("/models")
def models(): return list(RUNS)


@router.get("/capabilities")
def capabilities(model:str="SmolVLM base"):
    if model not in RUNS: raise HTTPException(404,"Unknown model")
    try: return analyze(model)
    except (ValueError,OSError) as e: raise HTTPException(409,str(e))


@router.post("/designs",status_code=202)
def design(body:Design):
    if not runtime()["design"]: raise HTTPException(409, runtime()["reason"])
    if set(body.focus)-set(analyze()["ranked"]): raise HTTPException(422,"Insufficient diagnostic support")
    uid="study-"+secrets.token_hex(6)
    cmd=[sys.executable,"-m","visibench.adapt.design",str(HOME/uid),"--seed",str(secrets.randbelow(2**30)),
         "--focus",*body.focus,"--targeted",str(body.targeted),"--challenge",str(body.challenge)]
    launch("generation",cmd,HOME/"jobs"/(uid+".log"))
    return {"id":uid}


@router.get("/studies")
def studies():
    return sorted(p.name for p in HOME.glob("*") if p.is_dir() and p.name!="jobs" and
                  re.fullmatch(r"pilot01|study-[0-9a-f]{12}",p.name))


@router.get("/studies/{uid}")
def study(uid:str):
    p=directory(uid)
    runs=[]
    for folder in sorted((p/"runs").glob("*")):
        status=folder/"status.json"
        if not status.is_file(): continue
        item=read(status)
        config=folder/"training_config.json"
        history=folder/"training_history.jsonl"
        result=folder/"verification.json"
        if item["state"]=="running" and (folder/"worker.lock").exists():
            from visibench.evaluation.storage import lock
            try:
                with lock(folder/"worker.lock"):
                    item=dict(item,state="failed",error="Training worker exited before completion")
            except OSError: pass
        runs.append(dict(id=folder.name,**item,history=complete_steps(history),
            config=read(config) if config.is_file() else None,verification=read(result) if result.is_file() else None))
    ready=(p/"freeze.json").is_file()
    return dict(id=uid,ready=ready,protocol=read(p/"protocol.json") if ready else None,runs=runs,
        stage="ready" if ready else ("failed" if (p/"error.json").exists() else "preparing"),
        comparison=read(p/"comparison/results.json") if (p/"comparison/results.json").is_file() else None)


@router.post("/studies/{uid}/train",status_code=202)
def training(uid:str,body:Training):
    if not runtime()["training"]: raise HTTPException(409, runtime()["reason"])
    p=directory(uid)
    if not (p/"freeze.json").is_file(): raise HTTPException(409,"Dataset preparation incomplete")
    name=body.arm if body.preset=="pilot" and body.lr==1e-4 and body.seed==731 and not (p/"runs"/body.arm).exists() else body.arm+"-"+secrets.token_hex(4)
    cmd=[str(ML),"-m","visibench.adapt.pilot",str(p),body.arm,"--output",str(p/"runs"/name)]
    cmd+=["--lr",str(body.lr),"--seed",str(body.seed)]
    if body.preset=="demo": cmd+=["--steps","1"]
    launch("gpu",cmd,p/"logs"/(name+".log"))
    return {"id":name}


@router.post("/studies/{uid}/cancel/{job}")
def cancel(uid:str,job:str):
    p=directory(uid)
    if not re.fullmatch(r"(targeted|general)(-[a-f0-9]{8})?",job): raise HTTPException(404,"Unknown job")
    status=p/"runs"/job/"status.json"
    if not status.exists() or read(status)["state"]!="running": raise HTTPException(409,"Job is not running")
    (status.parent/"cancel").touch()
    return {"requested":True}


@router.post("/studies/{uid}/compare",status_code=202)
def compare(uid:str):
    p=directory(uid)
    if (p/"comparison/results.json").is_file():
        return {"id":uid}
    if not runtime()["training"]: raise HTTPException(409,runtime()["reason"])
    if not all((p/"runs"/a/"verification.json").exists() for a in ("general","targeted")):
        raise HTTPException(409,"Complete both pilot arms first")
    launch("gpu",[str(ML),"-m","visibench.adapt.pilot",str(p),"evaluate"],p/"logs/comparison.log")
    return {"id":uid}

