"""Run explicitly with the ML interpreter. The integration case requires CUDA and weights."""
import pytest
torch=pytest.importorskip("torch",reason="run optional ML tests with .venv-ml")
from visibench.common import ROOT, read, records
from visibench.models.adapter import SmolVLM
from .smoke_train import convert,answer_labels,targets,batch


def test_prompt_image_answer_padding_mask():
    ids=torch.tensor([[1,10,10,5,8,9,2,0]])
    mask=answer_labels(ids,ids[:,:4],ids.ne(0),10,2)
    assert mask.tolist()==[[-100,-100,-100,-100,8,9,-100,-100]]
    with pytest.raises(ValueError): answer_labels(ids,ids[:,:3]+1,ids.ne(0),10,2)
    with pytest.raises(ValueError): answer_labels(ids,ids[:,:6],ids.ne(0),10,2)


def test_invalid_configuration():
    class Unknown(torch.nn.Module):
        config=type("Config",(),{"text_config":type("Text",(),{"num_hidden_layers":2})()})()
    with pytest.raises(ValueError,match="layout"): targets(Unknown())
    with pytest.raises(ValueError): convert({"messages":[]})


@pytest.mark.skipif(not torch.cuda.is_available(),reason="CUDA integration requires a GPU")
def test_real_processor_supervision_and_invalid_image():
    folder=ROOT/read("training_manifest.json")["train"]["qa"]
    row=records(folder/"conversations.jsonl")[0]
    engine=SmolVLM().load()
    try:
        data,info=batch(engine,folder,row)
        assert info["decoded_targets"]==row["messages"][1]["content"]
        assert info["visual_tokens"]>0
        assert (data["labels"][data["input_ids"]==engine.model.config.image_token_id]==-100).all()
        assert data["labels"].ne(-100).sum()==info["supervised_tokens"]
        assert len(targets(engine.model))==64
        with pytest.raises(FileNotFoundError): engine.predict(folder/"missing.png","What is shown?")
    finally:
        engine.unload()

