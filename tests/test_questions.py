"""Hand-calculated examples and end-to-end QA export regressions."""
from decimal import Decimal as D
import json
from pathlib import Path

import pytest

from dataset_factory.config import GenerationConfig
from dataset_factory.pipeline import generate
from dataset_factory.qa.answers import compute
from dataset_factory.qa.dataset import generate_questions, read_lines, validate_questions
from dataset_factory.qa.reference import verify_reference
from dataset_factory.qa.templates import MATRIX, REGISTRY, wording
from dataset_factory.qa.visibility import Ineligible, View


@pytest.fixture(autouse=True)
def isolated_registry(tmp_path,monkeypatch):
    monkeypatch.setenv("VISIBENCH_QA_REGISTRY",str(tmp_path/"scope"/"registry.json"))


def test_persistent_split_binding():
    from dataset_factory.qa.registry import bind
    record={"identities":["example-hash"],"split":"train"}
    bind([record],write=True)
    bind([record],write=False)
    with pytest.raises(Ineligible,match="split conflict"):
        bind([{**record,"split":"validation"}],write=True)


def test_export_paths_across_windows_drives():
    from pathlib import PureWindowsPath
    from dataset_factory.qa.dataset import export_path
    assert export_path(PureWindowsPath("F:/dataset/chart.png"),PureWindowsPath("C:/qa"))=="F:/dataset/chart.png"


def fixture(kind="table",sub="mixed",values=("-2.25","3.75","0","4.50"),exact=True,unit="kg"):
    cats=("Jan","Feb","Mar","Apr")
    vals=tuple(map(D,values))
    return View(cats,("North","South"),unit,{"North":vals,"South":tuple(map(D,("1","2","3","4")))} if exact else {},
                {"North":tuple(map(float,vals)),"South":(22,80,41,100)},12,kind,sub)


def solve(op,v,indices):
    t=REGISTRY[op]
    p={"series":"North","categories":[v.categories[i] for i in indices]}
    a=compute(t,v,p)
    verify_reference(t,v,p,a)
    return a


@pytest.mark.parametrize("op,indices,expected",[
    ("lookup",[0],"-2.25"),("higher",[0,1],"Feb"),("greater",[0,1],False),
    ("highest",[],"Apr"),("lowest",[],"Jan"),("above",[0],3),
    ("sum",[0,1],"1.50"),("difference",[0,1],6),("total",[],6),
    ("mean",[],"1.50"),("row_gap",[0,1],7),("ratio",[0,1],"-0.60"),
    ("change",[1,2],"-100.00"),("row_max",[],"Apr"),("groups",[0,1,2,3],-3)])
def test_hand_calculated(op,indices,expected):
    assert solve(op,fixture(),indices)["answer"]==expected


@pytest.mark.parametrize("op,indices,expected",[("interval",[],["Jan","Feb"]),("drop",[],["Feb","Mar"]),
                                               ("net",[],"North"),("series_high",[0],"South"),
                                               ("falls",[],1),("direction",[],"mixed")])
def test_line_operations(op,indices,expected):
    assert solve(op,fixture("line","trend"),indices)["answer"]==expected


def test_printed_percentages_and_fractional_contributions():
    pie=fixture("pie","exploded",("16","33","44","7"),unit="%")
    assert solve("percent",pie,[0])["answer"]==16
    assert solve("pie_gap",pie,[0,1])["answer"]==17
    table=fixture(values=("1","2","3","3"))
    assert solve("share",table,[0])["answer"]=="11.11"
    assert solve("joint",table,[0,1])["answer"]=="33.33"
    assert solve("top_share",fixture(values=("1","2","3","4")),[])["answer"]=="40.00"
    assert solve("ratio",fixture(values=("-1","8","3","4")),[0,1])["answer"]=="-0.13"
    assert "halves rounded away" in wording(REGISTRY["share"],table,{"series":"North","categories":["Jan"]},0)


def test_undefined_and_ambiguous():
    with pytest.raises(Ineligible,match="zero denominator"): solve("ratio",fixture(),[1,2])
    with pytest.raises(Ineligible,match="baseline"): solve("change",fixture(),[0,1])
    with pytest.raises(Ineligible,match="extrema"): solve("highest",fixture(values=("4","3","2","4")),[])
    with pytest.raises(Ineligible,match="undefined contribution"): solve("share",fixture(),[0])
    for kind,sub in [("bar","grouped"),("line","seasonal"),("pie","standard")]:
        hidden=fixture(kind,sub,exact=False)
        with pytest.raises(Ineligible): solve("percent" if kind=="pie" else "lookup",hidden,[0])
        with pytest.raises(Ineligible,match="close"): solve("higher",hidden,[0,1])
    with pytest.raises(Ineligible): solve("sum",fixture("bar","stacked"),[0,1])
    assert solve("stack",fixture("bar","stacked",exact=False),[])["answer"]=="Apr"


def test_reference_rejects_wrong_answer():
    v=fixture()
    p={"series":"North","categories":["Jan"]}
    a=compute(REGISTRY["lookup"],v,p)
    a["answer"]="3"
    with pytest.raises(Ineligible): verify_reference(REGISTRY["lookup"],v,p,a)


def test_unit_mismatch_and_displayed_rounding(tmp_path):
    from dataset_factory.qa.visibility import visible
    out=tmp_path/"source"
    generate(GenerationConfig(count=1,visual_type="table",output=str(out)))
    record=next(read_lines(out/"manifest.jsonl"))
    record["series_units"]={next(iter(record["series"])):"incompatible"}
    with pytest.raises(Ineligible,match="units"):
        visible(record,out/record["image_path"])
    # The table formatter uses six significant digits. Answer from the drawn cell.
    record.pop("series_units")
    record["series"][next(iter(record["series"]))][0]=1234.56789
    from dataset_factory.schemas import Sample
    from dataset_factory.generators import GENERATORS
    from dataclasses import fields
    from hashlib import sha256
    image=tmp_path/"rounded.png"
    GENERATORS["table"](Sample(**{f.name:record[f.name] for f in fields(Sample)}),image)
    record["image_sha256"]=sha256(image.read_bytes()).hexdigest()
    v=visible(record,image)
    assert v.exact[v.series[0]][0]==D("1234.57")


def test_targeted_generation_and_shortfall(tmp_path):
    source=tmp_path/"training"
    generate(GenerationConfig(count=4,visual_type="table",difficulty="medium",output=str(source)))
    out=tmp_path/"qa"
    report=generate_questions(source,out,count=12,per_image=1,filters={"visual_type":["table"],
                              "question_category":["arithmetic"],"question_difficulty":["hard"]},
                              targets={"visual_type":{"table":1}})
    assert report["accepted"]==4 and report["shortfall"]==8
    assert all(r["template_id"]=="row_gap_v1" for r in read_lines(out/"questions.jsonl"))


@pytest.mark.parametrize("kind,sub",[(k,s) for k,subs in MATRIX.items() for s in sorted(subs)])
def test_subtype_has_compatible_operation(kind,sub):
    v=fixture(kind,sub)
    assert any(t.supports(v) for t in REGISTRY.values())
    assert REGISTRY["stack"].supports(v)==(sub=="stacked")


def test_deterministic_exports_and_tamper_detection(tmp_path):
    src=tmp_path/"sources"/"diagnostic"
    generate(GenerationConfig(count=4,seed=27,split="diagnostic",output=str(src)))
    a,b=tmp_path/"first",tmp_path/"second"
    for out in [a,b]:
        generate_questions(src,out,seed=7,per_image=2,chat=True)
        assert validate_questions(out)["validated"]>=4
    assert (a/"questions.jsonl").read_bytes()==(b/"questions.jsonl").read_bytes()
    rows=list(read_lines(a/"questions.jsonl"))
    assert len({r["content_fingerprint"] for r in rows})==len(rows)
    assert all(set(r)=={"image","question"} for r in read_lines(a/"inference.jsonl"))
    assert len(list(read_lines(a/"conversations.jsonl")))==len(rows)
    rows[0]["answer"]="corrupt"
    (a/"questions.jsonl").write_text("\n".join(map(json.dumps,rows)))
    with pytest.raises(Ineligible): validate_questions(a)


def test_split_and_benchmark_protection(tmp_path):
    from dataset_factory.qa.dataset import split_check
    src=tmp_path/"source"
    generate(GenerationConfig(count=1,visual_type="table",split="benchmark",output=str(src)))
    out=tmp_path/"questions"
    generate_questions(src,out)
    before=(out/"questions.jsonl").read_bytes()
    with pytest.raises(Ineligible,match="benchmark"): generate_questions(src,out,overwrite=True)
    assert before==(out/"questions.jsonl").read_bytes()
    r=next(read_lines(src/"manifest.jsonl"))
    with pytest.raises(Ineligible,match="split"):
        split_check({"one":(r,None),"two":({**r,"split":"train"},None)},src,out)

