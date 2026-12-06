"""Replay a fixed paired panel on the reported Daily Page Views image."""
from api.inference import trained_adapters
from visibench.models.adapter import SmolVLM
from visibench.models.ollama import OllamaVision
from visibench.common import ROOT,EXP,records
from visibench.evaluation.storage import append,digest,read
from visibench.evaluation.scoring import score
import uuid
def main():
    folder=ROOT/"interactive/datasets/6870a9a91fa2d7ebb14fb58eae77e22e/dataset"
    r=records(folder/"manifest.jsonl")[0]
    image=folder/r["image_path"]
    assert digest(image)==r["image_sha256"] and r["categories"][2]=="Thu" and [r["series"][k][2] for k in ("Home","Catalog")]==[4035,1765]
    tests=[("What is the value of Home on Thursday?",4035),("What is the value of Catalog on Thursday?",1765),("What is the value of Home on Wednesday?",2790),("Which day has 4035 Home views? Copy the printed day label.","Thu"),("Which column has 1765 views on Thursday?","Catalog"),("Which is higher on Thursday, Home or Catalog?","Home"),("How many more views did Home receive than Catalog on Thursday?",2270)]
    out=ROOT/"interactive/table_diagnostics"/uuid.uuid4().hex
    out.mkdir(parents=True)
    for key,adapter in {"base":None,"smoke":EXP/"adapter",**trained_adapters(),"ollama":None}.items():
        engine=OllamaVision(24,42) if key=="ollama" else SmolVLM(adapter,max_new_tokens=24)
        try:
            engine.load()
            for q,a in tests:
                p=engine.predict(image,q)
                append(out/"records.jsonl",dict(model=key,revision=engine.get_model_info()["revision"],weights=digest(adapter/"adapter_model.safetensors") if adapter else None,image_sha256=r["image_sha256"],question=q,answer=a,**p,**score(dict(answer_type="integer" if isinstance(a,int) else "categorical",answer=a),p["raw_response"])))
        except Exception as e:append(out/"errors.jsonl",dict(model=key,error=str(e)))
        finally:engine.unload()
if __name__=="__main__":main()
