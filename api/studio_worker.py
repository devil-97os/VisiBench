import os
import sys
from .workspace import HOME,folder,state,generate
from visibench.evaluation.storage import lock

def work(kind,path):
    guard=HOME/"workers"/kind
    guard.mkdir(parents=True,exist_ok=True)
    try:
        with lock(guard):
            if kind=="datasets":
                from .workspace import ROOT
                os.environ["VISIBENCH_QA_REGISTRY"]=str(HOME/"split_registry.json")
                generate(path)
            else:
                from .inference import evaluate
                evaluate(path)
    except OSError:
        state(path,"failed","Worker busy or storage unavailable")
    except Exception as exc:
        state(path,"failed",str(exc) if str(exc)=="No eligible questions for these settings" else "Generation or evaluation failed")
if __name__=="__main__":
    kind,uid=sys.argv[1:]
    work(kind,folder(kind,uid))

