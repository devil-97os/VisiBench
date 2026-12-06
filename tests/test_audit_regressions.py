import json
from dataclasses import fields

import pytest

from dataset_factory.config import GenerationConfig, SPLITS
from dataset_factory import pipeline
from dataset_factory.generators import base
from dataset_factory.schemas import Sample
from dataset_factory.validator import validate_dataset


def records(root):
    return [json.loads(line) for line in (root / "manifest.jsonl").read_text(encoding="utf-8").splitlines()]


def build(tmp_path, name, **options):
    root = tmp_path / name / "dataset"
    report = pipeline.generate(GenerationConfig(output=str(root), count=4, **options))
    assert report["generated"] == 4
    return root


def test_same_seed_produces_identical_metadata_and_pixels(tmp_path):
    first = build(tmp_path, "first", seed=815)
    second = build(tmp_path, "second", seed=815)
    assert records(first) == records(second)
    for record in records(first):
        assert (first / record["image_path"]).read_bytes() == (second / record["image_path"]).read_bytes()


def test_numeric_and_style_seed_independence(tmp_path, monkeypatch):
    first = records(build(tmp_path, "first", seed=816))
    different = records(build(tmp_path, "different", seed=817))
    assert {r["image_sha256"] for r in first}.isdisjoint(r["image_sha256"] for r in different)
    assert {r["content_fingerprint"] for r in first}.isdisjoint(r["content_fingerprint"] for r in different)
    derive_seed = pipeline.derive_seed
    monkeypatch.setattr(pipeline, "derive_seed",
                        lambda master, split, index, stream:
                        derive_seed(master, split, index, stream) + (stream == "style"))
    restyled = records(build(tmp_path, "restyled", seed=816))
    for original, updated in zip(first, restyled, strict=True):
        assert original["raw_values"] == updated["raw_values"]
        assert original["categories"] == updated["categories"]
        assert original["seeds"]["data"] == updated["seeds"]["data"]
        assert original["seeds"]["style"] != updated["seeds"]["style"]
    assert any(a["image_sha256"] != b["image_sha256"] for a, b in zip(first, restyled, strict=True))


def test_independent_split_namespaces_and_existing_benchmark_protection(tmp_path):
    assert len({pipeline.derive_seed(900, split, 0, "data") for split in SPLITS}) == len(SPLITS)
    benchmark = build(tmp_path, "benchmark", split="benchmark", seed=900)
    before = {p.relative_to(benchmark): p.read_bytes() for p in benchmark.rglob("*") if p.is_file()}
    with pytest.raises(FileExistsError):
        pipeline.generate(GenerationConfig(count=1, split="benchmark", output=str(benchmark)))
    assert before == {p.relative_to(benchmark): p.read_bytes() for p in benchmark.rglob("*") if p.is_file()}


def test_registry_rejects_equivalent_data_from_another_split(tmp_path, monkeypatch):
    first = tmp_path / "train"
    pipeline.generate(GenerationConfig(count=1, visual_type="bar", seed=12, split="train", output=str(first)))
    original = records(first)[0]
    make_data = pipeline.make_data
    calls = 0

    def repeat_first(*args):
        nonlocal calls
        calls += 1
        if calls != 1:
            return make_data(*args)
        return (original["semantic_domain"], original["title"], original["categories"][::-1],
                list(reversed(original["series"])), original["units"],
                {name: [float(value) for value in values[::-1]] for name, values in original["series"].items()})

    monkeypatch.setattr(pipeline, "make_data", repeat_first)
    second = tmp_path / "validation"
    report = pipeline.generate(GenerationConfig(count=1, visual_type="line", seed=102, split="validation", output=str(second)))
    assert report["generated"] == report["duplicates"] == report["rejected"] == 1
    assert records(second)[0]["seeds"]["data"] == pipeline.derive_seed(102, "validation", 0, "data") + 1


def test_validation_detects_tampered_image(tmp_path):
    root = build(tmp_path, "tamper", seed=49)
    assert validate_dataset(root) == []
    path = root / records(root)[0]["image_path"]
    with path.open("ab") as handle:
        handle.write(b"tampered")
    assert any("image SHA-256 mismatch" in error for error in validate_dataset(root))


def test_legacy_doughnut_renderer_still_reads_old_subtype(tmp_path, monkeypatch):
    root = build(tmp_path, "pie", seed=51, visual_type="pie")
    record = records(root)[0]
    assert all(r["subtype"] in ("standard", "exploded") for r in records(root))
    sample = Sample(**{field.name: record[field.name] for field in fields(Sample)})
    sample.subtype = "doughnut"
    finish = base.finish

    def check_ring(fig, sample, path):
        assert all(0 < wedge.width < 1 for wedge in fig.axes[0].patches)
        finish(fig, sample, path)

    monkeypatch.setattr(base, "finish", check_ring)
    base.render_pie(sample, tmp_path / "legacy_doughnut.png")
