"""Official HTTPS REST interfaces. Credentials stay in headers on fixed provider hosts."""
import base64
import http.client
import json
import math
import re
import time
from email.utils import parsedate_to_datetime
from urllib.parse import quote
from PIL import Image
from visibench.common import ROOT
from .adapter import INSTRUCTION

MODELS={"gemini":["gemini-3.5-flash-lite","gemini-2.5-flash"],"groq":["qwen/qwen3.8-27b"]}
HOST={"gemini":"generativelanguage.googleapis.com","groq":"api.groq.com"}


def credential(provider):
    for line in (ROOT/".env").read_text(encoding="utf-8-sig").splitlines():
        name,_,value=line.partition("=")
        name=name.strip().upper()
        value=value.strip().strip("'\042")
        if name==provider.upper()+"_API_KEY" or (provider=="groq" and "GROQ" in name and value.startswith("gsk_")):
            if value:
                return value
    raise ValueError(f"Missing {provider} credential")


class ApiError(Exception):
    def __init__(self,reason,delay=0):
        super().__init__(reason)
        self.reason,self.delay=reason,delay


def call(provider,path,body=None):
    key=credential(provider)
    headers={"Content-Type":"application/json","User-Agent":"VisiBench/1.0"}
    if provider=="gemini":
        headers["x-goog-api-key"]=key
    else:
        headers["Authorization"]="Bearer "+key
    conn=http.client.HTTPSConnection(HOST[provider],timeout=45)
    try:
        conn.request("GET" if body is None else "POST",path,None if body is None else json.dumps(body).encode(),headers)
        response=conn.getresponse()
        raw=response.read().decode("utf-8").replace(key,"[redacted]")
        if response.status>=400:
            reason={400:"bad_request",401:"authentication",403:"permission",404:"unavailable_model",
                    413:"unsupported_image",429:"rate_limit"}.get(response.status,"temporary" if response.status>=500 else "http_error")
            if reason=="rate_limit" and re.search(r"per.?day|daily|\b(?:tpd|rpd)\b",raw,re.I):
                reason="daily_quota"
            delay=response.getheader("Retry-After","0")
            try:
                seconds=float(delay) if delay.replace(".","",1).isdigit() else parsedate_to_datetime(delay).timestamp()-time.time()
            except (TypeError,ValueError,OverflowError):
                seconds=0
            raise ApiError(reason,max(0,seconds))
        return json.loads(raw)
    except TimeoutError:
        raise ApiError("timeout") from None
    except (OSError,http.client.HTTPException):
        raise ApiError("network") from None
    except (UnicodeError,ValueError):
        raise ApiError("malformed_response") from None
    finally:
        conn.close()


def discover(provider):
    data=call(provider,"/v1beta/models?pageSize=1000" if provider=="gemini" else "/openai/v1/models")
    if provider=="gemini":
        return {r["name"].removeprefix("models/"):r.get("version") for r in data["models"]
                if "generateContent" in r.get("supportedGenerationMethods",[])}
    return {r["id"]:str(r.get("created","")) for r in data["data"] if r.get("active",True)}


def parameters(provider,model):
    if provider=="gemini":
        params=dict(temperature=0,maxOutputTokens=128)
        params["thinkingConfig"]=({"thinkingBudget":0} if model=="gemini-2.5-flash" else {"thinkingLevel":"minimal"})
        return params
    return dict(temperature=0,max_completion_tokens=128,reasoning_effort="none")


def payload(provider,model,image,question):
    with Image.open(image) as im:
        mime=Image.MIME[im.format]
    encoded=base64.b64encode(image.read_bytes()).decode("ascii")
    prompt=question+"\n"+INSTRUCTION
    settings=parameters(provider,model)
    if provider=="gemini":
        return dict(contents=[dict(role="user",parts=[dict(inlineData=dict(mimeType=mime,data=encoded)),dict(text=prompt)])],
                    generationConfig=settings)
    return dict(model=model,messages=[dict(role="user",content=[dict(type="image_url",image_url=dict(url=f"data:{mime};base64,{encoded}")),
                     dict(type="text",text=prompt)])],**settings)


def estimate(image,question,provider="gemini"):
    with Image.open(image) as im:
        w,h=im.size
    visual=2048 if provider=="groq" else max(1024,math.ceil(w/16)*math.ceil(h/16))
    return 512+len(question.encode())+visual+128


def predict(provider,model,image,question):
    start=time.perf_counter()
    path="/v1beta/models/"+quote(model,safe="")+":generateContent" if provider=="gemini" else "/openai/v1/chat/completions"
    raw=call(provider,path,payload(provider,model,image,question))
    try:
        if provider=="gemini":
            candidate=next(iter(raw.get("candidates",[])),{})
            text="".join(p.get("text","") for p in candidate.get("content",{}).get("parts",[]) if not p.get("thought"))
            usage=raw.get("usageMetadata",{})
            version=raw.get("modelVersion")
            finish=candidate.get("finishReason") or raw.get("promptFeedback",{}).get("blockReason")
            inp,output=usage.get("promptTokenCount"),usage.get("candidatesTokenCount")
        else:
            choice=raw["choices"][0]
            text=choice["message"]["content"] or ""
            usage=raw.get("usage",{})
            version=raw.get("model")
            finish=choice["finish_reason"]
            inp,output=usage.get("prompt_tokens"),usage.get("completion_tokens")
        if not isinstance(text,str) or not isinstance(raw,dict):
            raise TypeError
    except (KeyError,TypeError,AttributeError,IndexError):
        raise ApiError("malformed_response") from None
    return dict(raw_response=text,provider_response=raw,returned_version=version,input_tokens=inp,output_tokens=output,
                finish_reason=finish,latency_seconds=time.perf_counter()-start)

