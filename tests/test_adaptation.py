"""Pilot integrity tests use verified artifacts and deliberately mismatched pairs."""
import asyncio
import json
import shutil
from collections import Counter
import pytest
from pydantic import ValidationError
from api.main import app
from api.adaptation import Training, directory, study
from api.inference import trained_adapters
from visibench.common import records
from visibench.adapt.capabilities import analyze, failure, summary
from visibench.adapt.design import HOME, ROLES, panel, read
from visibench.adapt.pilot import paired
from visibench.evaluation.storage import digest, lock
from dataset_factory.qa.dataset import validate_questions
from fastapi import HTTPException

PILOT=HOME/"pilot01"


def test_supported_focus():
    a=analyze()
    assert a["overall"]["n"]==100
    for k in a["ranked"]:
        v=a["groups"]["question_category"][k]
        assert v["n"]>=8 and v["lower"]<=v["accuracy"]<=v["upper"]
    assert summary([{"correct":False}]*16)["upper"]==pytest.approx(.19361,abs=.001)


@pytest.mark.parametrize(("row","reason"),[
    ({"status":"incorrect","answer_type":"decimal","reason":"outside declared tolerance"},"numerical mismatch"),
    ({"status":"incorrect","reason":"requested ratio format differs"},"answer format mismatch"),
    ({"status":"inference_failure","error":"CUDA out of memory"},"GPU memory error"),
    ({"status":"timeout"},"timeout"),({"status":"unparseable"},"unparseable")])
def test_failure_observations(row,reason):
    assert failure(row)==reason


def test_target_independence_and_frozen_evidence():
    seen=set()
    for role in ROLES:
        folder,rows=panel(PILOT,role)
        ids={r["image_sha256"] for r in rows}
        assert len(ids)==len(rows) and not ids&seen
        seen.update(ids)
        verified=validate_questions(folder)
        assert verified["validated"]>=len(rows)
        if role=="targeted":
            assert Counter(r["mixture_component"] for r in rows)==dict(target=12,general=5,challenge=3)
            assert all(r["question_category"] in read(PILOT/"protocol.json")["focus"] for r in rows if r["mixture_component"]=="target")


def test_tampered_panel(tmp_path):
    for file in ["protocol.json","freeze.json","targeted/qa/panel.jsonl"]:
        dst=tmp_path/file
        dst.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(PILOT/file,dst)
    with dst.open("ab") as f: f.write(b" ")
    with pytest.raises(ValueError,match="changed"):panel(tmp_path,"targeted")


def test_matched_runs_and_reload():
    assert set(trained_adapters())>={"adapt:pilot01:general","adapt:pilot01:targeted"}
    for arm in ("general","targeted"):
        p=PILOT/"runs"/arm
        v=read(p/"verification.json")
        assert v["frozen_digest_before"]==v["frozen_digest_after"] and v["adapter_digest_before"]!=v["adapter_digest_after"]
        assert v["weights_sha256"]==digest(p/"adapter/adapter_model.safetensors")
        assert all(r["grad_norm"]>0 for r in records(p/"training_history.jsonl"))
        assert len(records(PILOT/"comparison"/(arm+".jsonl")))==16
    a,b=[records(PILOT/"comparison"/(k+".jsonl")) for k in ("general","targeted")]
    assert paired(a,b)==read(PILOT/"comparison/results.json")["pairs"]["general to targeted"]
    changed=[dict(b[0],answer="corrupt"),*b[1:]]
    with pytest.raises(ValueError): paired(a,changed)
    assert paired([dict(a[0],correct=False)],[dict(a[0],correct=True)])["gained"]==1


def test_training_config_and_resource_lock(tmp_path):
    with pytest.raises(ValidationError):Training(arm="heldout")
    with pytest.raises(ValidationError):Training(arm="general",preset="unbounded")
    with pytest.raises(ValidationError):Training(arm="general",lr=999)
    with pytest.raises(ValidationError):Training(arm="general",seed=-1)
    with pytest.raises(HTTPException):directory("../experiments")
    with lock(tmp_path),pytest.raises(OSError),lock(tmp_path): pass
    assert all(x["state"]=="completed" for x in study("pilot01")["runs"] if x["id"] in ("general","targeted"))


def test_api_contract():
    async def get():
        sent=[]
        async def send(event): sent.append(event)
        async def receive(): return {"type":"http.request","body":b""}
        await app(dict(type="http",asgi={"version":"3.0"},http_version="1.1",method="GET",scheme="http",
            path="/api/studio/research/studies/pilot01",raw_path=b"/api/studio/research/studies/pilot01",
            query_string=b"",headers=[],client=("127.0.0.1",1234),server=("localhost",80)),receive,send)
        assert sent[0]["status"]==200
        return json.loads(sent[-1]["body"])
    assert asyncio.run(get())["ready"]



def test_running_job_cancellation_and_crash_detection(tmp_path,monkeypatch):
    from api import adaptation
    from visibench.evaluation.storage import write
    monkeypatch.setattr(adaptation,"HOME",tmp_path)
    job=tmp_path/"pilot01/runs/general"
    lease=job/"worker.lock"
    lease.mkdir(parents=True)
    write(job/"status.json",{"state":"running","arm":"general","steps":5})
    (job/"training_history.jsonl").write_bytes(b'{"step":1}\n{"step":')
    with lock(lease):
        live=study("pilot01")["runs"][0]
        assert live["state"]=="running" and live["history"]==[{"step":1}]
        assert adaptation.cancel("pilot01","general")=={"requested":True}
        assert (job/"cancel").exists()
    assert study("pilot01")["runs"][0]["state"]=="failed"


def test_scoped_ollama_release(monkeypatch):
    from visibench.models import ollama
    requests=[]
    monkeypatch.setattr(ollama,"request",lambda endpoint,body: requests.append((endpoint,body)))
    engine=ollama.OllamaVision(12,42)
    engine.unload()
    assert not requests
    engine.used_locally=True
    engine.unload()
    assert requests==[("generate",{"model":ollama.TAG,"keep_alive":0})]
