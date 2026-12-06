"""Explicit user-requested inference. Store interactive outputs outside official runs."""
import json
import os
import subprocess
import time
from visibench.common import CACHE,EXP,REV,ROOT,MODEL
from visibench.evaluation.storage import read,write,shared_lock,digest
from visibench.models import cloud,ollama
from visibench.models.adapter import INSTRUCTION
from .ml_runtime import runtime
from .workspace import HOME,ML,image_and_truth,state

LOCAL={"smol":"SmolVLM Base","lora":"SmolVLM LoRA","ollama":"Qwen3-VL · Ollama"}

def trained_adapters():
    result={}
    for proof in (ROOT/"adaptation").glob("*/runs/*/verification.json"):
        folder=proof.parent
        if (folder/"status.json").exists() and read(folder/"status.json")["state"]=="completed":
            result["adapt:"+folder.parents[1].name+":"+folder.name]=folder/"adapter"
    return result


def catalog():
    from visibench.evaluation.cloud_run import LIMITS
    try: tags=ollama.request("tags")["models"]
    except Exception: tags=[]
    installed=next((m for m in tags if m["name"].lower()==ollama.TAG.lower()),None)
    device,reason=runtime()
    result=[]
    paths={"smol":None,"lora":EXP/"adapter",**trained_adapters()}
    for key,folder in paths.items():
        label=LOCAL.get(key) or f"{folder.parents[2].name} / {folder.parent.name}"
        ok=bool(device)
        detail=reason
        if folder and ok:
            try:
                config=read(folder/"adapter_config.json")
                training=read(folder.parent/"training_config.json")
                if config["base_model_name_or_path"]!=MODEL or training["revision"]!=REV or config["peft_type"]!="LORA" or config.get("revision") not in (None,REV):
                    raise ValueError("Adapter revision mismatch")
                weights=folder/"adapter_model.safetensors"
                if not weights.is_file() or (key.startswith("adapt:") and digest(weights)!=read(folder.parent/"verification.json")["weights_sha256"]):
                    raise ValueError("Adapter weights unavailable or changed")
                detail+=f" · {training['steps']} optimizer steps"
            except (OSError,KeyError,ValueError):
                ok,detail=False,"Mount a verified adapter for the pinned SmolVLM revision"
        result.append(dict(key=key,label=label,available=ok,revision=REV,model=MODEL,reason=detail))
    try:
        info=ollama.request("show",{"model":ollama.TAG}) if installed else {}
        vision="vision" in info.get("capabilities",[]) and info.get("details",{}).get("quantization_level")=="Q4_K_M" and not info.get("remote_host")
    except (OSError,ValueError,RuntimeError):
        vision=False
    result.append(dict(key="ollama",label=LOCAL["ollama"],available=bool(vision),revision=(installed or {}).get("digest"),model=ollama.TAG,
                       reason="Installed locally" if vision else "Start host Ollama with the configured Q4_K_M vision model"))
    for key in cloud.MODELS:
        path=ROOT/"experiments"/(key+"_diagnostic")
        info=read(path/"experiment.json") if (path/"experiment.json").exists() else {}
        try: configured=bool(cloud.credential(key))
        except (ValueError,OSError): configured=False
        events=[]
        for ledger in (path/"requests.json",HOME/"quota"/key/"requests.json"):
            if ledger.exists(): events.extend(e for e in read(ledger) if time.time()-e["at"]<86400)
        exhausted=len(events)>=LIMITS[key][2] or sum(e['tokens'] for e in events)>=LIMITS[key][3] or any(e["status"]=="daily_quota" for e in events)
        ok=configured and bool(info.get("revision")) and info.get("model") in cloud.MODELS[key]
        result.append(dict(key=key,label="Gemini" if key=="gemini" else "Qwen · Groq",available=bool(ok),
            model=info.get("model"),revision=info.get("revision"),limits=LIMITS[key],requests_24h=len(events),
            reason=("Cache only · daily quota reached" if exhausted else "Confirm free plan · provider access checked on request") if ok else ("Mount the backend credential file for this provider" if not configured else "No supported free model in the recorded provider configuration")))
    return result


def local_predict(key,path,question,options):
    from visibench.models.adapter import SmolVLM
    if key=="ollama":
        engine=ollama.OllamaVision(options.get("max_tokens",24),options.get("seed",42))
        engine.options.update({k:options[k] for k in ("temperature","top_p") if k in options})
        engine.options["num_ctx"]=options.get("context",4096)
    else:
        if not (CACHE/"model.safetensors").exists(): raise ValueError("Missing local checkpoint")
        adapter=EXP/"adapter" if key=="lora" else trained_adapters()[key] if key.startswith("adapt:") else None
        if adapter and key.startswith("adapt:") and digest(adapter/"adapter_model.safetensors")!=read(adapter.parent/"verification.json")["weights_sha256"]:
            raise ValueError("Adapter checksum changed")
        device,reason=runtime()
        if not device: raise ValueError(reason)
        engine=SmolVLM(adapter,max_new_tokens=options.get("max_tokens",24),device=device)
    engine.load()
    try:
        result=engine.predict(path,question)
        info=engine.get_model_info()
        result.update(revision=info["revision"],model=info["model"],configuration=getattr(engine,"options",info))
        if key!="ollama" and adapter: result["adapter_sha256"]=digest(adapter/"adapter_model.safetensors")
        return result
    finally:
        engine.unload()


def evaluate(path):
    from visibench.evaluation.cloud_run import fetch,LIMITS
    from visibench.evaluation.scoring import score
    req=read(path/"input.json")
    image,question,truth=image_and_truth(req)
    results=[]
    available={m["key"]:m for m in catalog()}
    for key in req["models"]:
        state(path,"running","Running "+available[key]["label"],results=results)
        try:
            if not available[key]["available"]: raise ValueError("Model unavailable")
            if key in cloud.MODELS:
                if not req["free_only"]: raise ValueError("Confirm the free plan")
                official=ROOT/"experiments"/(key+"_diagnostic")
                store=HOME/"quota"/key
                (store/"cache").mkdir(parents=True,exist_ok=True)
                with shared_lock(official):
                    model=available[key]["model"]
                    versions=cloud.discover(key)
                    if model not in versions: raise ValueError("Provider model unavailable")
                    if not available[key]["revision"] or available[key]["revision"]!=versions[model]: raise ValueError("Provider revision changed")
                    r=fetch(key,model,versions[model],image,question,store,LIMITS[key])
                    r.pop("provider_response",None)
                    r.update(model=model,revision=r["returned_version"],configuration=cloud.parameters(key,model))
            elif key=="ollama":
                r=local_predict(key,image,question,req["options"])
            else:
                payload=json.dumps(dict(key=key,path=str(image),question=question,options=req["options"]))
                proc=subprocess.run([str(ML),"-m","api.local_predict"],input=payload,capture_output=True,
                    text=True,encoding="utf-8",cwd=ROOT,timeout=240,env=dict(os.environ,HF_HUB_OFFLINE="1",PYTHONIOENCODING="utf-8"))
                if proc.returncode: raise RuntimeError("Local inference process failed")
                r=json.loads(proc.stdout)
                if r.get("error"): raise RuntimeError(r["error"])
            results.append(dict(key=key,**r,reference_type="independently verified" if truth else "user-provided" if req.get("reference") else "unverified",reference=truth["display_answer"] if truth else req.get("reference"),scoring=score(truth,r["raw_response"]) if truth else None))
        except Exception as exc:
            from visibench.models.cloud import ApiError
            reason=str(exc) if isinstance(exc,ApiError) or str(exc) in ("GPU busy with another local VisiBench job","CUDA out of memory","Local inference process failed","Model unavailable","Provider revision changed","Provider model unavailable") else "Request failed or resource busy"
            results.append(dict(key=key,error=reason,scoring=None))
        write(path/"results.json",dict(usage="interactive",question=question,reference=truth["display_answer"] if truth else req.get("reference"),
              reference_type="verified" if truth else "user-provided" if req.get("reference") else "unverified",results=results))
    state(path,"completed","Finished",results=results)

