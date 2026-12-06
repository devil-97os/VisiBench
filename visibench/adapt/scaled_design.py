"""Prepare the staged Phase 5 trial. All checkpoint decisions precede held-out inference."""
from visibench.common import ROOT, records
from visibench.adapt.design import prepare, ROLES
from visibench.adapt.prepare import independent
from visibench.evaluation.storage import write, digest
from dataset_factory.qa.dataset import sources
from dataset_factory.qa.visibility import visible
from .worked import solution

STUDY=ROOT/"scaled"/"stage100"

def main():
    spec=prepare(STUDY,612731,["arithmetic","multi_step"],sizes=dict(general=100,targeted=100,validation=40,heldout=200))
    groups={r:records(STUDY/r/"images/manifest.jsonl") for r in ROLES}
    for previous in sorted((ROOT/"adaptation").glob("*/freeze.json")):
        for r in ROLES:
            groups[previous.parent.name+r]=records(previous.parent/r/"images/manifest.jsonl")
    independent(groups)
    views=sources(STUDY/"targeted/images")
    worked={}
    for row in records(STUDY/"targeted/qa/panel.jsonl"):
        if row["template_id"] in ("sum_v2","difference_v2","pair_share_v2"):
            meta,img=views[row["image_id"]]
            v=visible(meta,img)
            worked[row["sample_id"]]=solution(row,v)
    write(STUDY/"worked.json",worked)
    write(STUDY/"trial.json",dict(protocol=digest(STUDY/"protocol.json"),worked=digest(STUDY/"worked.json"),
        arms=["general","targeted","curriculum","worked"],optimizer_seed=731,lr=.0001,steps=25,
        selection="minimum mean direct-answer validation loss among updates 5, 15, 25; earlier wins ties",
        early_stop="stop after two consecutive validation degradations",rank=8,alpha=16,accumulation=4,
        evaluator="greedy, neutral answer-only prompt, maximum 24 new tokens; scorer 1.0.2",
        expansion="Defer 500-example arms unless the selected targeted checkpoint reduces validation loss by at least 10% versus base and outperforms general on validation loss."))
if __name__=="__main__": main()

