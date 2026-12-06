"""Matched development probes. Only the text control contains the explicitly supplied operands."""
import argparse
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction
from visibench.common import ROOT,records
from visibench.evaluation.storage import append,read,write,lines,digest
from visibench.evaluation.scoring import score
from visibench.models.adapter import SmolVLM,prompt_messages

OUT=ROOT/"scaled/probes"

def prepare():
    from dataset_factory.qa.dataset import sources
    from dataset_factory.qa.visibility import visible,Ineligible
    OUT.mkdir(parents=True,exist_ok=False)
    counts=Counter()
    tasks=[]
    for meta,img in sources(ROOT/"testing/v2_audit/dataset").values():
        typ=meta["visual_type"]
        if counts[typ]>=3:continue
        try:v=visible(meta,img)
        except Ineligible:continue
        if not v.exact:continue
        s,col=next(iter(v.exact.items()))
        x,y=col[:2]
        if min(x,y)<=0 or x==y:continue
        a,b=v.categories[:2]
        share=(100*y/(x+y)).quantize(Decimal(1),rounding=ROUND_HALF_UP)
        assert int(share)==int(Fraction(100*y)/Fraction(x+y)+Fraction(1,2))
        qs=[("first",f"What is the printed value for {a} in {s}, in {v.unit}?",x),
            ("second",f"What is the printed value for {b} in {s}, in {v.unit}?",y),
            ("sum",f"What is the sum of the printed values for {a} and {b} in {s}?",x+y),
            ("difference",f"What is the absolute difference between the printed values for {a} and {b} in {s}?",abs(x-y)),
            ("share",f"Of the combined printed values of {a} and {b} in {s}, what percentage comes from {b}? Round halves up to the nearest whole percent.",share)]
        for op,q,ans in qs:
            for mode in (["image"] if op in ("first","second") else ["image","text"]):
                tasks.append(dict(image=str(img.relative_to(ROOT)),image_sha256=meta["image_sha256"],mode=mode,op=op,
                    visual_type=typ,question=q if mode=="image" else f"Values in {s}: {a} = {x}, {b} = {y} ({v.unit}). "+q,
                    answer_type="decimal",answer=str(ans),answer_unit="%" if op=="share" else v.unit,numerical_tolerance=0))
        counts[typ]+=1
    if sorted(counts.values())!=[3]*4: raise ValueError(counts)
    lines(OUT/"tasks.jsonl",tasks)

def run():
    import torch
    from .smoke_train import saved_equal
    engine=SmolVLM().load()
    try:
        rows=records(OUT/"tasks.jsonl")
        path=OUT/"predictions.jsonl"
        for r in rows[len(records(path)) if path.exists() else 0:]:
            if r["mode"]=="image":
                pred=engine.predict(ROOT/r["image"],r["question"])
                raw=pred["raw_response"]
            else:
                turns=prompt_messages(r["question"])
                turns[0]["content"]=turns[0]["content"][1:]
                prompt=engine.processor.apply_chat_template(turns,tokenize=False,add_generation_prompt=True)
                inputs=engine.processor.tokenizer(prompt,return_tensors="pt",add_special_tokens=False).to("cuda")
                with torch.inference_mode():
                    ids=engine.model.generate(**inputs,max_new_tokens=24,do_sample=False,use_cache=True)
                raw=engine.processor.tokenizer.decode(ids[0,inputs.input_ids.shape[1]:],skip_special_tokens=True)
            append(path,dict(**r,raw_response=raw,**score(r,raw)))
    finally:engine.unload()
    folder=ROOT/"adaptation/pilot01/runs/targeted/adapter"
    engine=SmolVLM(folder).load()
    try:
        saved_equal(engine.model,folder)
        r=rows[0]
        data,stats=engine.encode(ROOT/r["image"],prompt_messages(r["question"]),True)
        with torch.inference_mode():
            active=engine.model(**data).logits[:,-1].float()
            with engine.model.disable_adapter(): base=engine.model(**data).logits[:,-1].float()
        delta=(active-base).abs()
        write(OUT/"adapter_ablation.json",dict(sha256=digest(folder/"adapter_model.safetensors"),
              active=engine.model.active_adapters,max_logit_delta=delta.max().item(),mean_logit_delta=delta.mean().item(),input=stats))
    finally:engine.unload()

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("action",choices=["prepare","run"])
    a=p.parse_args()
    (prepare if a.action=="prepare" else run)()

