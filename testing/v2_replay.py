"""Repeat the audit in temporary storage, measure process memory and compare exact outputs."""
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from dataset_factory.config import load_config
from dataset_factory.pipeline import generate
from dataset_factory.qa.dataset import generate_questions,validate_questions
from dataset_factory.validator import validate_dataset
from testing.audit import peak_working_set,dump
from visibench.evaluation.storage import digest
from visibench.common import ROOT

def main():
    cfg=load_config(ROOT/"configs/v2_audit.yaml")
    audit=(ROOT/cfg.output).parent
    with TemporaryDirectory() as temp:
        folder=Path(temp)
        cfg.output=str(folder/"dataset")
        start=perf_counter()
        generate(cfg)
        errors=validate_dataset(cfg.output)
        if errors: raise ValueError(errors)
        elapsed=perf_counter()-start
        peak=peak_working_set()
        generate_questions(folder/"dataset",folder/"questions",seed=406002,count=300,per_image=5,preset="balanced")
        result=validate_questions(audit/"questions")
        for rel in ("dataset/manifest.jsonl","questions/questions.jsonl","questions/inference.jsonl"):
            if digest(folder/rel)!=digest(audit/rel): raise ValueError(f"replay differs: {rel}")
        dump(audit/"replay.json",dict(validated=result,image_generation_and_validation_seconds=elapsed,
             image_peak_working_set_bytes=peak,whole_pipeline_peak_bytes=peak_working_set(),
             manifest_sha256=digest(audit/"dataset/manifest.jsonl"),questions_sha256=digest(audit/"questions/questions.jsonl")))
if __name__=="__main__": main()

