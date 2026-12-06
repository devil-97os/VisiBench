"""One-off diagnostic run. Instrument the existing loopback transport inside this process."""
import base64
import hashlib
import io
import sys
from pathlib import Path
from PIL import Image
from visibench.models import ollama
from visibench.common import ROOT, records
from visibench.evaluation.runner import manifest, execute
from visibench.evaluation.panel import dataset, select, validate_source
from visibench.evaluation.storage import write, read, append

out=Path(__file__).resolve().parent
phase=sys.argv[1]
folder=ROOT/"testing/questions"
base=read(ROOT/"experiments/diagnostic_base/experiment.json")["protocol"]
index=dataset(folder)
cfg=dict(base["selection"],model=ollama.CLI_MODEL)
ids=[p["sample_id"] for p in base["panel"]]
if phase=="sanity":
    validate_source(folder)
    cfg.update(category=["extraction","comparison"],difficulty=["easy"],count=12,
               exclude_images=[p["image_sha256"] for p in base["panel"]])
    ids=select(index,cfg)
engine=ollama.OllamaVision(24,42).load()
if phase=="sanity_final":
    pilot=records(out/"sanity/predictions.jsonl")
    exclude={p["image_sha256"] for p in base["panel"]}|{p["image_sha256"] for p in pilot}
    ids=[r["sample_id"] for kind in ("bar","table","pie","line") for r in [v for v in pilot if v["visual_type"]==kind][:3]]
    candidates=sorted((r for r in index.values() if r["visual_type"]=="line" and r["image_sha256"] not in exclude),
                      key=lambda r:(r["question_category"] not in ("extraction","comparison"),r["question_difficulty"]=="hard",r["sample_id"]))
    for r in candidates:
        if r["image_sha256"] not in exclude:
            ids.append(r["sample_id"])
            exclude.add(r["image_sha256"])
        if len(ids)==12: break
    cfg.update(count=12,selection_policy="three per type, distinct images outside full panel; reuse pilot responses")
    lookup={(index[r["sample_id"]]["image_path"],r["question"]):r for r in pilot}
    live=engine.predict
    def cached(image,question):
        r=lookup.get((image.relative_to(folder).as_posix(),question))
        return dict(raw_response=r["raw_response"],latency_seconds=r["latency_seconds"]) if r else live(image,question)
    engine.predict=cached
assert engine.info["revision"].startswith("84f7ed8042fa")
original=ollama.request
def instrument(endpoint,payload=None):
    if endpoint!="chat":
        return original(endpoint,payload)
    message,=payload["messages"]
    assert set(message)=={"role","images","content"} and message["role"]=="user"
    raw=base64.b64decode(message["images"][0],validate=True)
    with Image.open(io.BytesIO(raw)) as im:
        size=im.size
    response=original(endpoint,payload)
    append(out/(phase+"_transport.jsonl"),dict(image_sha256=hashlib.sha256(raw).hexdigest(),
           size=size,image_bytes=len(raw),prompt=message["content"],server={k:v for k,v in response.items() if k!="message"}))
    return response
ollama.request=instrument
if phase=="sanity":
    controls={}
    for color in ("red","blue"):
        path=out/(color+".png")
        Image.new("RGB",(256,256),color).save(path)
        controls[color]=engine.predict(path,"What color fills the image?")
    write(out/"controls.json",controls)
spec=manifest(folder,index,ids,cfg,engine.info,engine.environment,"experimental")
spec["generation"]["ollama_options"]=engine.options
if phase=="full":
    assert spec["panel"]==base["panel"] and spec["dataset_fingerprint"]==base["dataset_fingerprint"]
print(execute(engine,out/phase,spec))
write(out/(phase+"_placement.json"),original("ps"))
traces=records(out/(phase+"_transport.jsonl"))[-len(ids):]
if phase=="sanity_final":
    original_traces=records(out/"sanity_transport.jsonl")[2:]+traces
    traces=[next(t for t in original_traces if t["image_sha256"]==index[i]["image_sha256"] and
                 t["prompt"]==index[i]["question"]+"\n"+engine.info["neutral_instruction"]) for i in ids]
completed=[r["sample_id"] for r in records(out/phase/"predictions.jsonl") if r["error"] is None]
assert [t["image_sha256"] for t in traces]==[index[k]["image_sha256"] for k in completed]
assert all(t["prompt"]==index[k]["question"]+"\n"+engine.info["neutral_instruction"] for k,t in zip(completed,traces,strict=True))
