"""Corrupt isolated V2 fixtures; the historical audit and registries stay read-only."""
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
import json
import pytest
from dataset_factory.config import GenerationConfig
from dataset_factory.pipeline import generate
from dataset_factory.qa.calibration import TEMPLATES,binding,check
from dataset_factory.qa.visibility import View
from dataset_factory.qa.dataset import generate_questions,validate_questions,write_lines,read_lines


def test_independent_percentage_oracle():
    vals=(Decimal(7),Decimal(9))
    view=View(("Alpha","Beta"),("Sales",),"orders",{"Sales":vals},{},12,"bar","vertical")
    t=TEMPLATES["pair_share"]
    p={"series":"Sales","categories":list(view.categories)}
    ans=binding(t,view,p)
    assert ans["answer"]==56
    check(t,view,p,ans)
    for mutation in ({"answer":44},{"answer_unit":"orders"},{"rounding_precision":2}):
        with pytest.raises(ValueError): check(t,view,p,dict(ans,**mutation))
    with pytest.raises(ValueError): check(t,replace(view,exact={"Sales":vals[::-1]}),p,ans)
    with pytest.raises(ValueError): binding(t,replace(view,exact={}),p)
    with pytest.raises(ValueError): binding(replace(t,level="easy"),view,p)


def test_replay_rejects_mutated_questions(tmp_path,monkeypatch):
    monkeypatch.setenv("VISIBENCH_QA_REGISTRY",str(tmp_path/"registry.json"))
    images,qa=tmp_path/"imageset",tmp_path/"qa"
    cfg=GenerationConfig(generator_version="2.0",count=2,visual_type="table",seed=149,output=str(images))
    generate(cfg)
    generate_questions(images,qa,count=2,per_image=2,preset="advanced")
    assert validate_questions(qa)["validated"]==2
    path=qa/"questions.jsonl"
    rows=list(read_lines(path))
    for key,value in (("answer","corrupt"),("answer_unit","invalid"),("reasoning_operations",7),
                      ("question_difficulty","unknown"),("image_sha256","changed")):
        write_lines(path,[dict(rows[0],**{key:value}),*rows[1:]])
        with pytest.raises(ValueError): validate_questions(qa)
    write_lines(path,[rows[0],rows[0]])
    with pytest.raises(ValueError): validate_questions(qa)
    with pytest.raises(FileExistsError): generate(replace(cfg,overwrite=True))

