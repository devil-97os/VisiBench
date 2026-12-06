"""Verify progress, cancellation and a paired experiment on a newly created study."""
import importlib.util
import json
from pathlib import Path
import sys
import time
import urllib.error

spec=importlib.util.spec_from_file_location("check_full",Path(__file__).with_name("check-full.py"))
check=importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)
out=Path(sys.argv[1])
study=json.loads((out/"study.json").read_text())["id"]
route="research/studies/"+study
if not check.api("research/runtime")["training"]:
    raise RuntimeError("Training runtime unavailable")
def track(arm,preset,cancel=False):
    info=check.api(route)
    if preset=="pilot" and any(r["id"]==arm and r["state"]=="completed" for r in info["runs"]):
        return
    for attempt in range(15):
        try:
            start=check.api(route+"/train",{"arm":arm,"preset":preset})["id"]
            break
        except urllib.error.HTTPError as exc:
            if exc.code!=409 or attempt==14: raise
            time.sleep(1)
    snapshots=[]
    requested=False
    for _ in range(600):
        runs=check.api(route)["runs"]
        r=next((r for r in runs if r["id"]==start),None)
        if r:
            n=len(r.get("history",[]))
            event=(r["state"],n)
            if not snapshots or snapshots[-1]!=event:
                snapshots.append(event)
            if cancel and r["state"]=="running" and not requested:
                check.api(route+"/cancel/"+start,{})
                requested=True
            if r["state"] in ("completed","failed","cancelled"):
                check.record(out/(start+"-monitor.json"),dict(id=start,events=snapshots,run=r))
                expected="cancelled" if cancel else "completed"
                if r["state"]!=expected:raise ValueError(r)
                return
        time.sleep(1)
    raise TimeoutError(start)

if not list(out.glob("general-*-monitor.json")):
    track("general","demo",True)
for arm in ("general","targeted"):
    track(arm,"pilot")
for attempt in range(15):
    try:
        check.api(route+"/compare",{})
        break
    except urllib.error.HTTPError as exc:
        if exc.code!=409 or attempt==14: raise
        time.sleep(1)
for _ in range(600):
    result=check.api(route).get("comparison")
    if result:
        check.record(out/"paired.json",result)
        break
    time.sleep(2)
else:raise TimeoutError("held-out evaluation")

