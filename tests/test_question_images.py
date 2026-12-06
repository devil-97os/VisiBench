"""Task-specific PNG integrity, export completeness, and answer-free image boundaries."""
import json
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from PIL import Image
import pytest

from dataset_factory.qa.question_image import render
from dataset_factory.qa.dataset import validate_questions
from submission_tools.demo import demo
from visibench.evaluation.runner import input_row


def test_wrap_and_raw_pixels(tmp_path):
    raw = tmp_path / "raw.png"
    Image.new("RGB",(256,300),(74,102,155)).save(raw)
    before = raw.read_bytes()
    question = "Compare the following totals: " + "Water " * 48 + "X" * 90
    png = render(raw,question)
    with Image.open(BytesIO(png)) as view:
        assert view.size[0] == 256 and view.height > 400
        assert view.crop((0,0,256,300)).getcolors() == [(256*300,(74,102,155))]
        assert view.crop((0,300,256,view.height)).convert("L").getextrema() == (0,255)
        assert not view.info
    assert raw.read_bytes() == before
    assert render(raw,question) == png
    with pytest.raises(ValueError,match="non-empty"):
        render(raw,"   ")


def test_task_package(tmp_path,monkeypatch):
    monkeypatch.setenv("VISIBENCH_QA_REGISTRY",str(tmp_path/"registry.json"))
    result = demo(tmp_path,4,620061)
    package = tmp_path / result["run"]
    qa = package / "qa"
    rows = [json.loads(line) for line in (qa/"questions.jsonl").read_text().splitlines()]
    assert len(rows) > 4
    assert len(set(r["question_image_path"] for r in rows)) == len(rows)
    with ZipFile(package/"tasks.zip") as archive:
        for row in rows:
            raw = qa / row["image_path"]
            output = row["question_image_path"]
            data = archive.read("qa/"+output)
            assert data == render(raw,row["question"])
            assert sha256(data).hexdigest() == row["question_image_sha256"]
            assert input_row(qa,row,{})["image_path"] == row["image_path"]
            assert input_row(qa,row,{"image_mode":"question"})["image_path"] == output
            with Image.open(raw) as original, Image.open(BytesIO(data)) as rendered:
                assert rendered.crop((0,0,*original.size)).tobytes() == original.convert("RGB").tobytes()
    (qa/rows[0]["question_image_path"]).write_bytes(b"damaged")
    with pytest.raises(ValueError,match="Question image"):
        validate_questions(qa)
