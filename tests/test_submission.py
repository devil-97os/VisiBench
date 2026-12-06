"""Independent corruption fixtures. Each case changes a fresh temporary copy."""
from copy import deepcopy
from types import SimpleNamespace
from decimal import Decimal
import json
import pytest
from matplotlib.figure import Figure
from dataset_factory.qa.visibility import inspect, Ineligible, View
from dataset_factory.qa.calibration import TEMPLATES,binding,check
from dataset_factory.qa.dataset import read_lines,write_lines,generate_questions,validate_questions
from dataset_factory.config import GenerationConfig
from dataset_factory.pipeline import generate
from dataset_factory.validator import validate_dataset
from visibench.adapt.pilot import paired

def test_invalid_layout():
    fig=Figure()
    ax=fig.subplots()
    ax.text(-10,1,"Clipped label")
    with pytest.raises(Ineligible,match="clipped text"):
        inspect(fig,SimpleNamespace(categories=["Jan"],series=["Sales"],visual_type="bar",subtype="vertical"))

def test_wrong_denominator():
    vals=(Decimal(20),Decimal(80))
    v=View(("A","B"),("Sales",),"units",{"Sales":vals},{},12,"bar","vertical")
    t=TEMPLATES["pair_share"]
    p=dict(series="Sales",categories=["A","B"])
    answer=binding(t,v,p)
    assert answer["answer"]==80
    with pytest.raises(Ineligible):check(t,v,p,dict(answer,answer=400))

def test_wrong_association():
    row=dict(sample_id="q1",question="How many?",answer=3,image_sha256="hash",template_id="lookup",correct=True)
    with pytest.raises(ValueError,match="Unpaired"):paired([row],[dict(row,sample_id="q2")])

@pytest.fixture(scope="module")
def corpus(tmp_path_factory):
    from unittest.mock import patch
    path=tmp_path_factory.mktemp("valid")
    with patch.dict("os.environ",VISIBENCH_QA_REGISTRY=str(path/"registry.json")):
        generate(GenerationConfig(generator_version="2.0",count=4,visual_type="table",seed=21990,output=str(path/"images")))
        generate_questions(path/"images",path/"qa",per_image=2,preset="balanced")
        assert validate_questions(path/"qa")["validated"]>1 and not validate_dataset(path/"images")
    return path

@pytest.mark.parametrize("change",["arithmetic","unit","duplicate","required","metadata","hash"])
def test_corruption(corpus,tmp_path,monkeypatch,change):
    import shutil
    root=tmp_path/"copy"
    shutil.copytree(corpus,root)
    monkeypatch.setenv("VISIBENCH_QA_REGISTRY",str(root/"registry.json"))
    if change in ("metadata","hash"):
        source=root/"images/manifest.jsonl"
        data=list(read_lines(source))
        if change=="metadata":next(iter(data[0]["series"].values()))[0]+=1
        else:data[0]["image_sha256"]="0"*64
        write_lines(source,data)
        assert validate_dataset(root/"images")
    else:
        source=root/"qa/questions.jsonl"
        data=list(read_lines(source))
        if change=="duplicate":data[1]["sample_id"]=data[0]["sample_id"]
        elif change=="required":del data[0]["template_id"]
        elif change=="unit":data[0]["answer_unit"]="corrupted unit"
        else:
            numerical=next(r for r in data if r["answer_type"] in ("integer","decimal"))
            numerical["answer"]=int(Decimal(str(numerical["answer"])))+99
        write_lines(source,data)
        with pytest.raises((ValueError,KeyError)):validate_questions(root/"qa")

