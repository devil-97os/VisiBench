"""Run a fixed diagnostic panel. Only image and question cross the prediction boundary."""
from hashlib import sha256
import torch
from visibench.common import ROOT, EXP, MODEL, REV, read, dump, append, records
from .adapter import SmolVLM, Input
from .check_environment import memory


def run(adapted=False):
    panel=read("training_manifest.json")["diagnostic_ids"]
    folder=ROOT/"testing/questions"
    qa=records(folder/"questions.jsonl")
    public=records(folder/"inference.jsonl")
    if len(qa)!=len(public): raise ValueError("Unaligned diagnostic exports")
    index={r["sample_id"]:i for i,r in enumerate(qa)}
    label="after" if adapted else "before"
    filename=f"inference_{label}.jsonl"
    (EXP/filename).unlink(missing_ok=True)
    before=memory()
    engine=SmolVLM(EXP/"adapter" if adapted else None).load()
    loaded=memory()
    config=engine.get_model_info()
    dump(f"processor_{label}.json",config)
    errors=0
    for sid in panel:
        i=index[sid]
        entry=public[i]
        if set(entry)!={"image","question"}: raise ValueError("Unexpected inference fields")
        item=Input(folder/entry["image"],entry["question"])
        try:
            result=engine.predict(item.image,item.question)
            result["error"]=None
        except Exception as exc:
            result={"error":f"{type(exc).__name__}: {exc}"}
            errors+=1
        truth=qa[i]
        if sha256(item.image.read_bytes()).hexdigest()!=truth["image_sha256"]:
            raise ValueError("Diagnostic image changed")
        if entry["question"]!=truth["question"] or entry["image"]!=truth["image_path"]:
            raise ValueError("Diagnostic export alignment error")
        result.update(sample_id=sid,question=item.question,image=entry["image"],image_sha256=truth["image_sha256"],
                      expected_answer=truth["display_answer"],unit=truth["answer_unit"],model_revision=REV,
                      processor_config=f"processor_{label}.json")
        append(filename,result)
    engine.unload()
    dump(f"memory_{label}.json",{"before_load":before,"after_load":loaded,"after_cleanup":memory()})
    if errors: raise RuntimeError(f"{errors} inference errors; inspect {filename}")
    print(label,len(panel),"successful predictions")


if __name__=="__main__":
    run()

