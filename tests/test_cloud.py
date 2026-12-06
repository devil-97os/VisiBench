import base64
import pytest
from PIL import Image
from visibench.models import cloud
from visibench.evaluation import cloud_run as run


@pytest.mark.parametrize("provider",cloud.MODELS)
def test_wire_and_cache(provider,tmp_path,monkeypatch):
    path=tmp_path/"image.png"
    Image.new("RGB",(20,20),"blue").save(path)
    model=cloud.MODELS[provider][0]
    body=cloud.payload(provider,model,path,"Color?")
    if provider=="gemini":
        image,text=body["contents"][0]["parts"]
        data=image["inlineData"]["data"]
        prompt=text["text"]
    else:
        image,text=body["messages"][0]["content"]
        data=image["image_url"]["url"].split(",")[1]
        prompt=text["text"]
    assert base64.b64decode(data)==path.read_bytes() and prompt=="Color?\n"+cloud.INSTRUCTION
    assert "answer" not in body
    raw=({"candidates":[{"content":{"parts":[{"text":"blue"}]}}],"modelVersion":"v"} if provider=="gemini" else
         {"choices":[{"message":{"content":"blue"},"finish_reason":"stop"}],"model":"v"})
    calls=[]
    def fake(*args):
        calls.append(1)
        if len(calls)==1: raise cloud.ApiError("temporary")
        return raw
    monkeypatch.setattr(cloud,"call",fake)
    monkeypatch.setattr(run.time,"sleep",lambda _:None)
    (tmp_path/"cache").mkdir()
    args=(provider,model,"v",path,"Color?",tmp_path,(10,99999,5,99999))
    assert run.fetch(*args)["raw_response"]=="blue"
    assert run.fetch(*args)["cache_hit"] and len(calls)==2
    with pytest.raises(cloud.ApiError,match="budget"):run.wait_for_budget([{"at":5,"tokens":7}],8,(1,20,1,50),10)
    assert run.wait_for_budget([{"at":5,"tokens":7}],8,(1,20,3,50),10)>0


def test_incomplete_denominator(tmp_path):
    from visibench.evaluation.storage import read
    m=dict(panel=[{"sample_id":"fixture"}],model="fixture",dataset_fingerprint="test")
    run.exports(tmp_path,m,[],[],"daily_quota")
    stats=read(tmp_path/"metrics.json")
    assert stats["overall_accuracy"] is None and stats["pending"]==1 and stats["incorrect"]==0


def test_http_errors_hide_credentials(monkeypatch):
    secret="private-fixture"
    class Connection:
        status=401
        def __init__(self,*args,**kwargs): pass
        def request(self,*args): assert secret not in args[1]
        def getresponse(self): return self
        def read(self): return secret.encode()
        def getheader(self,key,default): return default
        def close(self): pass
    monkeypatch.setattr(cloud,"credential",lambda p:secret)
    monkeypatch.setattr(cloud.http.client,"HTTPSConnection",Connection)
    with pytest.raises(cloud.ApiError,match="authentication") as err: cloud.call("gemini","/example")
    assert secret not in repr(err.value)


def test_offline_compatible_runs(tmp_path):
    from visibench.evaluation.multimodel import analyze
    boards=analyze(tmp_path/"reports",{"base":run.BASE,"wrong":tmp_path/"missing"})
    assert len(boards)==2 and boards[0]["correct"]==boards[1]["correct"]
    assert run.read(tmp_path/"reports/incompatible.json").keys()=={"wrong"}

