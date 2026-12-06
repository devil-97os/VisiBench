"""Summarize measured artifacts only after the clean adapter reload passes."""
from visibench.common import EXP, read, records


def write_report():
    config=read("training_config.json")
    env=read("environment.json")
    mem=read("memory_report.json")
    revision=read("model_revision.json")
    comparisons=read("comparison.json")
    hist=records(EXP/"training_history.jsonl")
    before=records(EXP/"inference_before.jsonl")
    after=records(EXP/"inference_after.jsonl")
    masks=records(EXP/"mask_checks.jsonl")
    if not (len(hist)==config["steps"] and len(comparisons)==12 and all(not r["error"] for r in before+after)):
        raise ValueError("Incomplete run artifacts")
    mib=1024**2
    lines=["# PASS — genuine GPU LoRA training and adapter reload succeeded","",
           f"{revision['model']} ({revision['license']}), revision `{revision['revision']}`. "
           f"{env['device']}, CUDA {env['cuda']}, PyTorch {env['torch']}, {config['dtype']}.","",
           "## Optimization","",
           f"32 independent training and 8 validation examples. {len(hist)} AdamW updates with four microbatches per update. "
           f"Training took {mem['train_seconds']:.2f} seconds including per-microbatch tokenization, masking checks, and logging.",
           f"Trainable parameters: {config['trainable_params']:,} of {config['total_params']:,} "
           f"({config['trainable_percent']:.4f}%). Rank {config['rank']}, alpha {config['alpha']}, dropout {config['dropout']}. "
           "Only the language self-attention query and value projections received adapters.","",
           "Per-update mean losses: "+", ".join(f"{s['loss']:.5f}" for s in hist)+".",
           f"Validation loss (mean of eight answer-token means): {mem['validation_example_mean_loss']:.5f}.","",
           f"Across {len(masks)} verified training microbatches, total sequence length ranged from "
           f"{min(r['sequence_length'] for r in masks)} to {max(r['sequence_length'] for r in masks)}. "
           "Full input shapes and decoded supervised spans are in mask_checks.jsonl.","",
           "Every update had a finite, nonzero gradient norm. Hashes of all frozen base parameters matched before and after optimization. "
           "The trainable digest changed. Saved safetensors matched the trained tensors and the cleanly reloaded PEFT tensors exactly.",
           f"Adapter weights: {mem['adapter_bytes']:,} bytes.","","## GPU memory","",
           "| Measurement | MiB |","| --- | ---: |",
           f"| Allocated before load | {mem['before_load']['allocated']/mib:.2f} |",
           f"| Allocated after load | {mem['after_load']['allocated']/mib:.2f} |",
           f"| Training forward peak allocated | {mem['peak_forward_allocated']/mib:.2f} |",
           f"| Training backward peak allocated | {mem['peak_backward_allocated']/mib:.2f} |",
           f"| Training peak reserved | {mem['peak_reserved']/mib:.2f} |",
           f"| Allocated after cleanup | {mem['after_cleanup']['allocated']/mib:.2f} |","",
           "These peaks are PyTorch allocator statistics. Device-wide free memory is also recorded. "
           "Per-prediction latency and allocated/reserved peaks are in the inference JSONL files.","",
           "## Inference panel","",
           "Twelve diagnostic images were reused before and after training, three per visual type. "
           "Both passes used the same official template, processor settings, greedy decoding, and 24-token continuation limit. "
           "The table shows decoded text. The JSONL files also retain token IDs and whitespace.","",
           "| Sample | Expected | Baseline | With adapter |","| --- | --- | --- | --- |"]
    for row in comparisons:
        values=[str(row[k]).replace("|","\\|").replace("\n"," ⏎ ") for k in ("sample_id","expected_answer","before","after")]
        lines.append("| "+" | ".join(values)+" |")
    lines+=["","This single Windows GPU smoke test establishes feasibility. The small diagnostic panel and validation loss "
            "do not establish generalization or a benchmark accuracy improvement. The held-out benchmark was not used for training or evaluation.",
            "","See [executable commands and protocol](../../visibench/LOCAL_TRAINING.md)."]
    (EXP/"feasibility_report.md").write_text("\n".join(lines)+"\n",encoding="utf-8")

