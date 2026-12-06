"""Optional integration test using the installed local ML environment."""
import json
import pytest
from visibench.common import ROOT, records
from visibench.models.adapter import Input,SmolVLM

torch=pytest.importorskip("torch")


@pytest.mark.skipif(not torch.cuda.is_available(),reason="local CUDA integration")
def test_real_padded_batch_and_beam_decoding():
    folder=ROOT/"testing/questions"
    excluded=set()
    for run in ("diagnostic_base","smoke_scored_base"):
        path=ROOT/"experiments"/run/"experiment.json"
        if path.exists():
            excluded.update(p["image_sha256"] for p in json.loads(path.read_text())["protocol"]["panel"])
    pool=[r for r in records(folder/"questions.jsonl") if r["image_sha256"] not in excluded]
    selected=[pool[0],next(r for r in pool if r["visual_type"]!=pool[0]["visual_type"])]
    engine=SmolVLM(max_new_tokens=2,num_beams=2).load()
    try:
        results=engine.predict_batch([Input(folder/r["image_path"],r["question"]) for r in selected])
        assert len(results)==2 and all(isinstance(r["raw_response"],str) for r in results)
        assert results[0]["batch_seconds"]==results[1]["batch_seconds"]>0
    finally:
        engine.unload()

