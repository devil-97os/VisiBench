import json
from pathlib import Path
import pytest
from PIL import Image
from dataset_factory.config import GenerationConfig
from dataset_factory.pipeline import generate
from dataset_factory.validator import validate_dataset
from dataset_factory.cli import main

@pytest.mark.parametrize("kind",["bar","line","pie","table"])
def test_generate_each_type(tmp_path,kind):
    out=tmp_path/kind
    report=generate(GenerationConfig(count=1,visual_type=kind,seed=15,output=str(out)))
    assert report["generated"]==1
    record=json.loads((out/"manifest.jsonl").read_text())
    with Image.open(out/record["image_path"]) as im: assert im.size==(768,512)
    assert record["image_sha256"] and record["content_fingerprint"]

def test_seed_determinism_and_style_independence(tmp_path):
    a=tmp_path/"left"/"a"; b=tmp_path/"right"/"b"
    generate(GenerationConfig(count=1,visual_type="bar",seed=8,output=str(a)))
    generate(GenerationConfig(count=1,visual_type="bar",seed=8,output=str(b),styles="academic"))
    ra=json.loads((a/"manifest.jsonl").read_text()); rb=json.loads((b/"manifest.jsonl").read_text())
    assert ra["raw_values"]==rb["raw_values"]

def test_existing_output_protected(tmp_path):
    out=tmp_path/"existing"; out.mkdir(); (out/"keep").write_text("x")
    with pytest.raises(FileExistsError): generate(GenerationConfig(count=1,output=str(out)))
    assert (out/"keep").exists()

def test_validate_manifest(tmp_path):
    out=tmp_path/"set"; generate(GenerationConfig(count=4,output=str(out)))
    assert validate_dataset(out)==[]

def test_pie_percentages_match_raw_values(tmp_path):
    out=tmp_path/"pie"; generate(GenerationConfig(count=1,visual_type="pie",seed=43,output=str(out),annotations=True))
    r=json.loads((out/"manifest.jsonl").read_text()); vals=next(iter(r["raw_values"].values()))
    expected=[float(f"{v/sum(vals)*100:.0f}") for v in vals]
    assert r["displayed_percentages"]==expected

def test_exact_duplicates_are_retried_across_sibling_runs(tmp_path):
    first=tmp_path/"train"; second=tmp_path/"validation"
    generate(GenerationConfig(count=1,visual_type="bar",seed=72,output=str(first)))
    report=generate(GenerationConfig(count=1,visual_type="bar",seed=72,output=str(second)))
    assert report["generated"]==1 and report["duplicates"]>=1
    a=json.loads((first/"manifest.jsonl").read_text()); b=json.loads((second/"manifest.jsonl").read_text())
    assert a["content_fingerprint"]!=b["content_fingerprint"]

def test_invalid_config():
    with pytest.raises(ValueError): GenerationConfig(count=0).validate()

def test_cli_generate_and_validate(tmp_path):
    out=tmp_path/"cli"
    assert main(["generate","--count","1","--type","table","--output",str(out)])==0
    assert main(["validate","--input",str(out)])==0
