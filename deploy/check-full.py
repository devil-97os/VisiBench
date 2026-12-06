"""Exercise the running application through its public HTTP interface. Local models only."""
import argparse
import hashlib
import json
from pathlib import Path
import time
import urllib.request

URL = "http://127.0.0.1:8080/api/studio/"
def api(path, body=None):
    payload = None if body is None else json.dumps(body).encode()
    req=urllib.request.Request(URL+path,data=payload,headers={"X-Visibench":"studio","Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=120) as response:
        return json.load(response)

def job(path):
    for _ in range(600):
        state=api(path)
        if state["status"]=="completed":return state
        if state["status"] in ("failed","cancelled"):raise RuntimeError(state)
        time.sleep(2)
    raise TimeoutError(path)

def record(path,value):
    path.write_text(json.dumps(value,indent=2),encoding="utf-8")

def main(out,mode):
    out.mkdir(parents=True,exist_ok=True)
    models=api("models")
    record(out/(mode+"-models.json"),models)
    if mode=="cpu":
        study=api("research/designs",{"focus":["arithmetic","multi_step"]})
        record(out/"study.json",study)
        ds=api("datasets",{"count":1,"visual":"table","per_image":2,"seed":812042})
        job("datasets/"+ds["id"])
        task=api("tasks/"+ds["id"])[0]
        url=URL+"tasks/"+ds["id"]+"/"+task["sample_id"]+"/image"
        for variant in ("raw","question"):
            with urllib.request.urlopen(url+"?variant="+variant) as r:
                data=r.read()
                assert data.startswith(b"\x89PNG")
                task[variant+"_hash"]=hashlib.sha256(data).hexdigest()
        assert task["raw_hash"]==task["image_sha256"]!=task["question_hash"]
        record(out/"task.json",dict(source=ds["id"],task=task))
    data=json.loads((out/"task.json").read_text())
    selected=["smol","lora","adapt:pilot01:general","ollama"] if mode=="cpu" else ["smol","lora","adapt:pilot01:targeted"]
    req=dict(source=data["source"],sample=data["task"]["sample_id"],models=selected)
    id=api("runs",req)["id"]
    result=job("runs/"+id)
    record(out/(mode+"-inference.json"),result)
    if any("error" in r for r in result["results"]):raise ValueError([r.get("error") for r in result["results"]])

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    p.add_argument("mode",choices=("cpu","gpu"))
    a=p.parse_args();main(a.output,a.mode)
