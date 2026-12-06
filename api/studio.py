"""Loopback-only interactive factory and inference endpoints."""
import io
import os
import secrets
import subprocess
import sys
import threading
from typing import Literal
from PIL import Image,ImageOps
from fastapi import APIRouter,Depends,HTTPException,Request
from fastapi.responses import FileResponse
from pydantic import BaseModel,ConfigDict,Field,model_validator
from dataset_factory.domains import DOMAINS
from dataset_factory.style_engine import FAMILIES
from dataset_factory.qa.calibration import TEMPLATES,PRESETS
from dataset_factory.config import SIZES,TYPES
from visibench.evaluation.storage import read,write
from .workspace import ROOT,HOME,create,folder,tasks,task,state,image_and_truth
from .inference import catalog,LOCAL,trained_adapters
from visibench.models.cloud import MODELS

def local_only(request:Request):
    from urllib.parse import urlsplit
    if request.client and request.client.host not in ("127.0.0.1","::1","testclient"):
        raise HTTPException(403,"Local workspace only")
    if request.method=="POST" and (request.headers.get("x-visibench")!="studio" or
        (request.headers.get("origin") and urlsplit(request.headers["origin"]).hostname not in ("localhost","127.0.0.1","::1"))):
        raise HTTPException(403,"Use the local workspace")

router=APIRouter(prefix="/api/studio",dependencies=[Depends(local_only)])
class Strict(BaseModel):
    model_config=ConfigDict(extra="forbid")

class Factory(Strict):
    visual:str="mixed"
    difficulty:Literal["balanced","easy","medium","hard"]="balanced"
    count:int=Field(4,ge=1,le=32)
    per_image:int=Field(2,ge=1,le=6)
    domain:str="mixed"
    style:str="random"
    complexity:Literal["mixed","easy","medium","hard"]="mixed"
    category:str="any"
    preset:str="balanced"
    distribution:dict[str,int]|None=None
    version:Literal["2.0","0.1.2"]="2.0"
    seed:int=Field(default_factory=lambda:secrets.randbelow(2**31),ge=0,lt=2**32)
    resolution:str="1024x768"
    name:str=Field("Generated dataset",min_length=1,max_length=64)
    @model_validator(mode="after")
    def supported(self):
        for v,allowed in [(self.visual,(*TYPES,"mixed")),(self.category,{"any",*(t.category for t in TEMPLATES.values())}),
                (self.preset,PRESETS),(self.domain,("mixed",*DOMAINS)),(self.style,("random",*FAMILIES)),(self.resolution,SIZES)]:
            if v not in allowed: raise ValueError("Unsupported generation setting")
        if self.version!="2.0" and self.preset!="balanced": raise ValueError("Presets require V2")
        if self.distribution is not None and (self.difficulty!="balanced" or set(self.distribution)!={"easy","medium","hard"} or
            min(self.distribution.values())<0 or sum(self.distribution.values())!=100): raise ValueError("Distribution must total 100 with balanced difficulty")
        return self

class Options(Strict):
    max_tokens:int|None=Field(None,ge=1,le=128)
    temperature:float|None=Field(None,ge=0,le=2)
    top_p:float|None=Field(None,gt=0,le=1)
    seed:int|None=Field(None,ge=0,lt=2**31)
    context:int|None=Field(None,ge=2048,le=4096)

class Evaluation(Strict):
    models:list[str]=Field(min_length=1,max_length=5)
    source:str|None=None
    sample:str|None=None
    upload:str|None=None
    question:str|None=Field(None,min_length=1,max_length=1500)
    reference:str|None=Field(None,max_length=256)
    options:Options=Field(default_factory=Options)
    free_only:bool=False
    @model_validator(mode="after")
    def supported(self):
        keys=set(self.models)
        if len(keys)!=len(self.models) or keys-set(LOCAL)-set(MODELS)-set(trained_adapters()): raise ValueError("Invalid models")
        if self.upload:
            if self.source or self.sample or not self.question: raise ValueError("Upload requires a custom question")
        elif not(self.source and self.sample): raise ValueError("Select a task")
        if self.question is not None and not self.question.strip(): raise ValueError("Empty question")
        if self.reference and not self.question: raise ValueError("Verified questions already have a reference")
        options=self.options.model_dump(exclude_none=True)
        if keys&set(MODELS) and (not self.free_only or options): raise ValueError("Cloud requests require free-plan confirmation and benchmark settings")
        if keys&({"smol","lora"}|set(trained_adapters())) and set(options)-{"max_tokens"}: raise ValueError("SmolVLM uses fixed greedy decoding")
        return self

mutex=threading.Lock()
active={}

def start(kind,config):
    with mutex:
        if kind in active and active[kind][1].poll() is None: raise HTTPException(409,"Another job is running")
        path=create(kind)
        write(path/"input.json",config)
        state(path,"queued","Starting")
        proc=subprocess.Popen([sys.executable,"-m","api.studio_worker",kind,path.name],cwd=ROOT,
            creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        active[kind]=(path.name,proc)
        return {"id":path.name}

def locate(kind,uid):
    try: path=folder(kind,uid)
    except ValueError: raise HTTPException(404,"Unknown identifier")
    if not path.is_dir(): raise HTTPException(404,"Unknown identifier")
    return path

def status(kind,uid):
    path=locate(kind,uid)
    s=read(path/"status.json")
    if s["status"] in ("queued","running") and kind in active and active[kind][0]==uid and active[kind][1].poll() is not None:
        s=read(path/"status.json")
        if s["status"] in ("queued","running"): state(path,"failed","Worker exited");s=read(path/"status.json")
    if kind=="datasets":
        s.update(images=len(list((path/"dataset/metadata").glob("*.json"))),settings=read(path/"input.json"))
    return s

@router.post("/datasets",status_code=202)
def submit(c:Factory): return start("datasets",c.model_dump())
@router.get("/datasets")
def listing():
    paths=sorted((HOME/"datasets").glob("*/status.json"),key=lambda p:p.stat().st_mtime,reverse=True)
    return [status("datasets",p.parent.name) for p in paths]
@router.get("/datasets/{uid}")
def inspect_dataset(uid:str): return status("datasets",uid)
@router.post("/datasets/{uid}/cancel")
def cancel(uid:str):
    with mutex:
        path=locate("datasets",uid)
        entry=active.get("datasets")
        if not entry or entry[0]!=uid or entry[1].poll() is not None: raise HTTPException(409,"Job is no longer running")
        entry[1].terminate();entry[1].wait()
        state(path,"cancelled","Cancelled")
        return status("datasets",uid)

@router.get("/tasks/{source}")
def gallery(source:str):
    try: _,rows=tasks(source)
    except (ValueError,OSError): raise HTTPException(404,"Dataset unavailable")
    return [dict(has_question_image=bool(r.get("question_image_path")), **{k:r[k] for k in ("sample_id","image_id","visual_type","question","display_answer","answer_unit",
            "question_difficulty","question_category","template_id","image_sha256","semantic_domain")}) for r in rows]
@router.get("/tasks/{source}/{sid}/image")
def image(source:str,sid:str,variant:Literal["raw","question"]="raw"):
    try:
        row,path=task(source,sid)
        if variant=="question":
            from visibench.evaluation.storage import digest
            qa,_=tasks(source)
            path=(qa / row.get("question_image_path","")).resolve()
            if path.parent != qa.resolve()/"question_images" or digest(path)!=row["question_image_sha256"]:
                raise ValueError("Question image unavailable")
    except (ValueError,OSError): raise HTTPException(404,"Image unavailable")
    return FileResponse(path)
@router.get("/datasets/{uid}/export/{fmt}")
def export(uid:str,fmt:Literal["jsonl","csv","chat","zip"]):
    path=locate("datasets",uid)
    if status("datasets",uid)["status"]!="completed": raise HTTPException(409,"Dataset not verified")
    file=path/{"zip":"dataset.zip","jsonl":"questions/questions.jsonl","csv":"questions/inspection.csv","chat":"questions/conversations.jsonl"}[fmt]
    return FileResponse(file,filename=file.name)
@router.get("/models")
def models(): return catalog()
@router.post("/runs",status_code=202)
def submit_eval(c:Evaluation):
    req=c.model_dump(exclude_none=True)
    models={m["key"]:m for m in catalog()}
    for key in c.models:
        if not models.get(key,{}).get("available"): raise HTTPException(409,models.get(key,{}).get("reason","Model unavailable"))
    try: image_and_truth(req)
    except (OSError,ValueError): raise HTTPException(422,"Invalid source task")
    return start("runs",req)
@router.get("/runs/{uid}")
def result(uid:str): return status("runs",uid)

@router.post("/uploads")
async def upload(request:Request):
    raw=bytearray()
    async for chunk in request.stream():
        raw.extend(chunk)
        if len(raw)>6*1024*1024: raise HTTPException(413,"Maximum file size is 6 MiB")
    try:
        with Image.open(io.BytesIO(raw)) as im:
            if im.format not in {"PNG","JPEG","WEBP"} or im.width*im.height>8_000_000 or max(im.size)>4096 or getattr(im,"is_animated",False): raise ValueError
            img=ImageOps.exif_transpose(im).convert("RGB")
        img.info.clear()
    except (ValueError,OSError,Image.DecompressionBombError): raise HTTPException(422,"Invalid still image (PNG, JPEG or WebP)")
    path=create("uploads");img.save(path/"image.png")
    return {"id":path.name}
@router.get("/uploads/{uid}/image")
def uploaded(uid:str): return FileResponse(locate("uploads",uid)/"image.png")

