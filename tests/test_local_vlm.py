"""Lightweight interface, isolation, split and history tests in the generator environment."""
from dataclasses import fields
import inspect
import pytest
from visibench import common
from visibench.models.adapter import Input, SmolVLM, prompt_messages
from visibench.adapt.prepare import independent


def test_inference_boundary():
    assert [f.name for f in fields(Input)]==["image","question"]
    assert list(inspect.signature(SmolVLM.predict).parameters)==["self","image","question"]
    for method in ("load","predict","predict_batch","unload","get_model_info"):
        assert callable(getattr(SmolVLM,method))
    parts=prompt_messages("Which bar is tallest?")[0]["content"]
    assert parts[0]=={"type":"image"}
    assert parts[1]["text"].startswith("Which bar is tallest?\n")


@pytest.mark.parametrize("bad",[None,{}, " "])
def test_bad_questions(bad):
    with pytest.raises(ValueError): prompt_messages(bad)


def test_prepared_data_collision():
    a={"categories":["Jan","Feb"],"series":{"North":[1,2]},"image_sha256":"a"}
    with pytest.raises(ValueError,match="Repeated"):
        independent({"diagnostic":[a],"train":[dict(a,image_sha256="b")]})


def test_history_serialization(tmp_path,monkeypatch):
    monkeypatch.setattr(common,"EXP",tmp_path)
    common.append("history.jsonl",{"loss":1.234})
    with pytest.raises(ValueError): common.append("history.jsonl",{"loss":float("nan")})
    assert common.records(tmp_path/"history.jsonl")==[{"loss":1.234}]

