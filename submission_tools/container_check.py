"""Execute clean independent containers and capture judge-facing measurements."""
import argparse
import json
from pathlib import Path
import subprocess
import time
import uuid

def command(args):
    start=time.monotonic()
    p=subprocess.run(["docker",*args],capture_output=True,text=True,encoding="utf-8",errors="replace")
    return p,time.monotonic()-start

def main(out):
    out.mkdir(parents=True,exist_ok=False)
    tag="visibench:judge"
    volume="visibench-test-"+uuid.uuid4().hex[:12]
    events=[]
    def call(name,args,expected=0):
        p,elapsed=command(args)
        events.append(dict(name=name,exit=p.returncode,expected=expected,seconds=elapsed,stdout=p.stdout[-4500:],stderr=p.stderr[-1600:]))
        (out/"checks.json").write_text(json.dumps(events,indent=2),encoding="utf-8")
        if (p.returncode==0)!=(expected==0):raise RuntimeError(f"{name} unexpected exit {p.returncode}: {p.stderr[-800:]}")
        return p.stdout
    call("build",["build","-t",tag,"."])
    call("image",["image","inspect",tag,"--format","{{.Id}} {{.Size}} {{.Config.User}}"])
    run=["run","--rm","--network","none","--memory","2g","--cpus","2","-v",volume+":/app/output"]
    call("offline environment",run+["--entrypoint","python",tag,"-c","import os,importlib.util; assert os.getuid()!=0 and not any(os.getenv(k) for k in ('GEMINI_API_KEY','GROQ_API_KEY')) and not importlib.util.find_spec('torch');print(os.getuid())"])
    call("health",run+[tag,"health"])
    call("historical findings",run+[tag,"history"])
    runs=[]
    for label,args in [("smoke",[]),("repeat",[]),("different",["--seed","620062"]),("repro",["--preset","repro"])]:
        r=json.loads(call(label,run+[tag,"demo",*args]).splitlines()[-1]);runs.append(r)
    if runs[0]["fingerprint"]!=runs[1]["fingerprint"] or runs[0]["fingerprint"]==runs[2]["fingerprint"]:raise ValueError("Seed replay failed")
    pkg="output/"+runs[-1]["run"]
    call("verify exported package",run+[tag,"validate",pkg])
    call("invalid size",run+[tag,"demo","--count","0"],expected=1)
    # Extract from our own fresh volume using docker cp, with no host permissions assumptions.
    cid=call("open export volume",["create","-v",volume+":/app/output",tag]).strip()
    try:call("copy example",["cp",cid+":/app/"+pkg,str(out/"sample")])
    finally:call("close export container",["rm",cid])
    script="from pathlib import Path; import json; p=Path("+repr(pkg)+")/'qa/questions.jsonl'; rows=[json.loads(x) for x in p.read_text().splitlines()];rows[0]['answer']='corrupted';p.write_text(''.join(json.dumps(r)+'\\n' for r in rows))"
    call("mutate disposable copy",run+["--entrypoint","python",tag,"-c",script])
    call("reject corrupted answer",run+[tag,"validate",pkg],expected=1)
    call("release test volume",["volume","rm",volume])
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("destination",type=Path);main(p.parse_args().destination)


