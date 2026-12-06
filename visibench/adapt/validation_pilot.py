"""Prospective validation-only LR selection followed by equal-budget paired training."""
import argparse
import subprocess
import sys
from pathlib import Path
from visibench.common import ROOT
from visibench.evaluation.storage import digest, lock, read, write


def run(root):
    root=root.resolve()
    directory=root/"selection"
    directory.mkdir(exist_ok=True)
    with lock(directory):
        plan=dict(candidates=[.0001,.00008],seed=731,steps_per_candidate=1,
                  training_arm="general",criterion="lowest mean validation answer-token loss; first listed breaks ties",
                  final_steps=5,protocol=digest(root/"protocol.json"),validation=read(root/"protocol.json")["sets"]["validation"]["panel"])
        plan_path=directory/"plan.json"
        if not plan_path.exists():
            if (root/"comparison").exists() or any((root/"runs"/a).exists() for a in ("general","targeted")):
                raise ValueError("Requires an unevaluated study with fresh controlled arms")
            write(plan_path,plan)
        elif read(plan_path)!=plan: raise ValueError("Selection protocol changed")

        def train(arm,out,rate,steps):
            if (out/"verification.json").exists():
                cfg=read(out/"training_config.json")
                if (cfg["lr"],cfg["steps"],cfg["seed"])!=(rate,steps,plan["seed"]): raise ValueError("Checkpoint mismatch")
                return
            subprocess.run([sys.executable,"-m","visibench.adapt.pilot",str(root),arm,"--output",str(out),
                            "--steps",str(steps),"--lr",str(rate),"--seed",str(plan["seed"])],cwd=ROOT,check=True)

        losses=[]
        for i,rate in enumerate(plan["candidates"]):
            out=directory/("candidate-"+str(i+1))
            train("general",out,rate,1)
            losses.append(read(out/"verification.json")["validation_example_mean_loss"])
        selected=plan["candidates"][losses.index(min(losses))]
        decision=dict(plan=digest(plan_path),rates=plan["candidates"],validation_losses=losses,selected_lr=selected)
        decision_path=directory/"decision.json"
        if decision_path.exists() and read(decision_path)!=decision: raise ValueError("Validation selection changed")
        if not decision_path.exists(): write(decision_path,decision)
        for arm in ("general","targeted"):
            train(arm,root/"runs"/arm,selected,5)
        subprocess.run([sys.executable,"-m","visibench.adapt.pilot",str(root),"evaluate"],cwd=ROOT,check=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("study",type=Path)
    run(parser.parse_args().study)

