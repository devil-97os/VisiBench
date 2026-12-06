"""Hand-calculated scoring and recovery cases, independent of real model answers."""
from copy import deepcopy
from dataclasses import asdict
from pathlib import Path

import pytest
from visibench.common import records
from visibench.evaluation.comparison import compare
from visibench.evaluation.metrics import breakdown, summarize
from visibench.evaluation.panel import dataset, select
from visibench.evaluation.runner import execute, rescore
from visibench.evaluation.scoring import score
from visibench.evaluation.storage import digest, fingerprint, lines, read, write


@pytest.mark.parametrize("raw,kind,answer,extra,status",[
    ("The answer is **125**.","integer",125,{},"correct"),
    ("125 units","integer",125,{"answer_unit":"units"},"correct"),
    ("-$1,250.50","decimal","-1250.50",{"answer_unit":"USD"},"correct"),
    ("1.25e-3","decimal",".00125",{},"correct"),
    ("1000 g","decimal",1,{"answer_unit":"kg"},"correct"),
    ("1000 USD","integer",1,{"answer_unit":"USD thousands"},"correct"),
    ("€125","integer",125,{"answer_unit":"USD"},"incorrect"),
    ("12.5 percent","decimal","12.5",{"answer_unit":"%"},"correct"),
    ("12.5 pp","decimal","12.5",{"answer_unit":"%"},"incorrect"),
    ("12.5 percentage points","decimal","12.5",{"answer_unit":"percentage points"},"correct"),
    ("0.125","decimal","12.5",{"answer_unit":"%"},"incorrect"),
    ("1/8","decimal",".125",{},"correct"),
    ("6:4","ratio","1.5",{},"correct"),
    ("6:4","ratio","3:2",{},"correct"),
    ("1.25 mWh","decimal","1.25",{"answer_unit":"MWh"},"incorrect"),
    ("3:2","ratio","1.5",{"ratio_format":"simplified_ratio"},"correct"),
    ("6:4","ratio","1.5",{"ratio_format":"simplified_ratio"},"incorrect"),
    ("3:2","decimal","1.50",{"rounding_precision":2,"answer_unit":"ratio"},"incorrect"),
    ("1.239","decimal","1.24",{"rounding_precision":2},"incorrect"),
    ("1.2","decimal","1.20",{"rounding_precision":2},"correct"),
    ("1.00000000000000001","decimal","1",{},"incorrect"),
    ("3.51","decimal","3.5",{"numerical_tolerance":".01"},"correct"),
    ("-101","decimal",-100,{"numerical_tolerance":".01","tolerance_policy":"relative"},"correct"),
    ("0.1","decimal",0,{"numerical_tolerance":".5","tolerance_policy":"relative"},"incorrect"),
    ("  ‘JANUARY.’ ","categorical","January",{},"correct"),
    ("Jan","categorical","January",{"answer_aliases":["Jan"]},"correct"),
    ("Jan","categorical","January",{},"incorrect"),
    ("Yes.","boolean",True,{},"correct"),
    ("No","boolean",True,{},"incorrect"),
    ("YES and NO","boolean",True,{},"ambiguous"),
    ("(B)","multiple_choice","West",{"choices":["East","West"]},"correct"),
    ("west","multiple_choice","B",{"choices":["East","West"]},"correct"),
    ("D","multiple_choice","West",{"choices":["East","West"]},"unparseable"),
    ("Jan → Feb","sequence",["Jan","Feb"],{},"correct"),
    ('["Feb","Jan"]',"sequence",["Jan","Feb"],{},"incorrect"),
    ("Maybe 123 or 124","integer",123,{},"ambiguous"),
    ("123 + 1 = 124. Final answer: 124.","integer",124,{},"correct"),
    ("Answer: 1. Answer: 2.","integer",1,{},"ambiguous"),
    ("1/0","decimal",0,{},"unparseable"),
    ("1e999999","decimal",1,{},"unparseable"),
    ("I cannot determine this.","integer",3,{},"refusal"),
    ("  ","integer",3,{},"empty"),
    ("many","integer",3,{},"unparseable"),
])
def test_score(raw,kind,answer,extra,status):
    result=score(dict(answer=answer,answer_type=kind,**extra),raw)
    assert result["status"]==status and result["correct"]==(status=="correct")
    assert result["reason"]


def test_valid_and_scheduled_denominators():
    statuses=["correct","incorrect","empty","ambiguous","refusal","timeout","inference_failure"]
    rows=[dict(status=s,latency_seconds=i+1,visual_type="bar",visual_subtype="grouped",
               visual_complexity="easy",semantic_domain="Sales",template_id="fixture",
               question_category="comparison",question_difficulty="easy") for i,s in enumerate(statuses)]
    g=summarize(rows)
    assert (g["count"],g["invalid"],g["failed_inference"])==(7,3,2)
    assert (g["overall_accuracy"],g["parsed_accuracy"],g["validity_rate"])==(1/7,1/2,2/7)
    assert (g["latency_mean"],g["latency_median"],g["latency_p95"],g["inference_seconds"])==(4,4,7,28)
    assert breakdown(rows)["visual_type+question_category"]["bar / comparison"]==g
    assert summarize(rows[2:])["parsed_accuracy"] is None


class FixtureAdapter:
    def __init__(self,answers):
        self.answers=iter(answers)
        self.seen=[]

    def predict_batch(self,items):
        results=[]
        for item in items:
            assert set(asdict(item))=={"image","question"}
            self.seen.append(item.question)
            answer=next(self.answers)
            if isinstance(answer,BaseException):
                raise answer
            results.append(dict(raw_response=answer,latency_seconds=.5))
        return results


@pytest.fixture
def panel(tmp_path):
    folder=tmp_path/"qa"
    folder.mkdir()
    source=[]
    for i,answer in enumerate([7,8,9]):
        img=folder/f"{i}.png"
        img.write_bytes(bytes([i]))
        source.append(dict(sample_id=str(i),image_id=f"img{i}",image_path=img.name,image_sha256=digest(img),
                   split="diagnostic",question=f"Value for product {i}?",answer=answer,answer_type="integer",
                   answer_unit="units",visual_type="bar",visual_subtype="vertical",question_category="extraction",
                   visual_complexity="medium",question_difficulty="easy",template_id="test",semantic_domain="sales"))
    lines(folder/"questions.jsonl",source)
    lines(folder/"inference.jsonl",({"image":r["image_path"],"question":r["question"]} for r in source))
    checksum=fingerprint([digest(folder/"questions.jsonl"),digest(folder/"inference.jsonl")])
    return dict(dataset_path=str(folder),dataset_fingerprint=checksum,panel=[
        {k:r[k] for k in ("sample_id","image_id","image_sha256","question")} for r in source],
        model_id="fixture",model_revision="1",adapter=None,processor={},selection={"seed":42},
        prompt={"instruction":"answer"},generation={"batch_size":1})


def test_dataset_integrity_and_selection(panel):
    folder=Path(panel["dataset_path"])
    index=dataset(folder)
    config={"seed":99,"count":2}
    assert select(index,config)==select(index,config)
    assert "0" not in select(index,dict(config,exclude_images=[index["0"]["image_sha256"]]))
    with pytest.raises(ValueError,match="infeasible"):
        select(index,dict(config,category=["arithmetic"]))
    (folder/"0.png").write_bytes(b"modified")
    with pytest.raises(ValueError,match="checksum"):
        dataset(folder)


def test_input_export_isolation(panel,tmp_path):
    folder=Path(panel["dataset_path"])
    inputs=records(folder/"inference.jsonl")
    inputs[0]["answer"]=7
    lines(folder/"inference.jsonl",inputs)
    with pytest.raises(ValueError,match="inference export"):
        dataset(folder)


def test_recovery_and_comparison(panel,tmp_path):
    base,adapted=tmp_path/"base",tmp_path/"adapted"
    with pytest.raises(KeyboardInterrupt):
        execute(FixtureAdapter(["6",KeyboardInterrupt()]),base,panel)
    assert len(records(base/"raw_predictions.jsonl"))==1
    with (base/"raw_predictions.jsonl").open("ab") as f:
        f.write(b'{"partial":')
    for key,value in [("prompt",{}),("model_revision","2"),("adapter",{"sha256":"x"}),("generation",{"batch_size":2})]:
        with pytest.raises(ValueError,match="incompatible resume"):
            execute(FixtureAdapter([]),base,dict(panel,**{key:value}),True)
    engine=FixtureAdapter(["8",TimeoutError("fixture timeout")])
    g=execute(engine,base,panel,True)
    assert len(engine.seen)==2 and g["correct"]==1 and g["failed_inference"]==1
    assert g==rescore(base)
    raw=digest(base/"raw_predictions.jsonl")
    assert execute(FixtureAdapter([]),base,panel,True)==g and digest(base/"raw_predictions.jsonl")==raw
    assert all(set(row)=={"image","question"} for row in records(base/"inference_inputs.jsonl"))
    execute(FixtureAdapter(["7","7",""]),adapted,dict(panel,adapter={"sha256":"x"}))
    diff=compare(base,adapted,tmp_path/"cmp")
    summary=diff["summary"]
    assert summary["incorrect_to_correct"]==summary["correct_to_incorrect"]==1
    assert summary["change_pp"]==0 and summary["invalid_transitions"]=={"timeout -> empty":1}
    assert diff["same_generation"] and diff["same_prompt"]
    bad=deepcopy(panel)
    bad["panel"]=bad["panel"][:-1]
    execute(FixtureAdapter(["7","8"]),tmp_path/"short",bad)
    with pytest.raises(ValueError,match="sample IDs"):
        compare(tmp_path/"short",base,tmp_path/"bad")
    with (base/"raw_predictions.jsonl").open("ab") as f:
        f.write(b"{}\n")
    with pytest.raises((KeyError,ValueError)):
        rescore(base)


def test_inference_failure(panel,tmp_path):
    g=execute(FixtureAdapter([RuntimeError("out of memory"),"8","9"]),tmp_path/"out",panel)
    assert g["statuses"]=={"inference_failure":1,"correct":2}
    assert g["overall_accuracy"]==2/3 and g["parsed_accuracy"]==1


def test_changed_source_and_comparison_policy(panel,tmp_path):
    a,b=tmp_path/"a",tmp_path/"b"
    execute(FixtureAdapter(["7","8","9"]),a,panel)
    execute(FixtureAdapter(["7","8","9"]),b,panel)
    rows=records(b/"predictions.jsonl")
    rows[1]["applied_tolerance"]=0.01
    lines(b/"predictions.jsonl",rows)
    m=read(b/"experiment.json")
    m["predictions_sha256"]=digest(b/"predictions.jsonl")
    write(b/"experiment.json",m)
    with pytest.raises(ValueError,match="scoring policy"):
        compare(a,b,tmp_path/"cmp")
    questions=Path(panel["dataset_path"])/"questions.jsonl"
    rows=records(questions)
    rows[0]["answer"]=100
    lines(questions,rows)
    with pytest.raises(ValueError,match="dataset fingerprint"):
        rescore(a)


def test_question_image_evaluation_is_opt_in(panel,tmp_path):
    from visibench.evaluation.runner import input_row
    folder=Path(panel["dataset_path"])
    rows=records(folder/"questions.jsonl")
    mode={"image_mode":"question"}
    with pytest.raises(ValueError,match="unavailable"):
        input_row(folder,rows[0],mode)
    image_dir=folder/"question_images"
    image_dir.mkdir()
    for row in rows:
        file=image_dir/(row["sample_id"]+".png")
        file.write_bytes(b"fixture "+row["sample_id"].encode())
        row.update(question_image_path=file.relative_to(folder).as_posix(),question_image_sha256=digest(file))
    lines(folder/"questions.jsonl",rows)
    panel["dataset_fingerprint"]=fingerprint([digest(folder/"questions.jsonl"),digest(folder/"inference.jsonl")])
    execute(FixtureAdapter(["7","8","9"]),tmp_path/"raw",panel)
    derived=dict(panel,selection=dict(panel["selection"],**mode),panel=[
        {k:r[k] for k in ("sample_id","image_id","image_sha256","question","source_image_sha256")}
        for r in (input_row(folder,row,mode) for row in rows)])
    execute(FixtureAdapter(["7","8","9"]),tmp_path/"derived",derived)
    sent=records(tmp_path/"derived/inference_inputs.jsonl")
    assert [Path(r["image"]).parent for r in sent]==[image_dir]*3
    assert all(set(r)=={"image","question"} for r in sent)
    with pytest.raises(ValueError):
        compare(tmp_path/"raw",tmp_path/"derived",tmp_path/"comparison")
