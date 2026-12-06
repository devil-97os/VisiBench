"""Reload the base and LoRA in a fresh interpreter and repeat the fixed panel."""
from visibench.common import EXP, read, records, dump
from visibench.models.smoke_inference import run
from visibench.models.adapter import SmolVLM
from .smoke_train import saved_equal


def main():
    engine=SmolVLM(EXP/"adapter").load()
    saved_equal(engine.model,EXP/"adapter")
    engine.unload()
    run(adapted=True)
    before=records(EXP/"inference_before.jsonl")
    after=records(EXP/"inference_after.jsonl")
    if len(before)!=12 or read("processor_before.json")!=read("processor_after.json"):
        raise ValueError("Diagnostic protocol mismatch")
    comparison=[]
    for a,b in zip(before,after,strict=True):
        for k in ("sample_id","image_sha256","question","input_stats","model_revision"):
            if a[k]!=b[k]: raise ValueError(f"Different {k} across runs")
        comparison.append({k:a[k] for k in ("sample_id","question","expected_answer")} |
                          {"before":a["raw_response"],"after":b["raw_response"]})
    dump("comparison.json",comparison)
    from .report import write_report
    write_report()
    print("Reload and comparison complete.")


if __name__=="__main__":
    main()

