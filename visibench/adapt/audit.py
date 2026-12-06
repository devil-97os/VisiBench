"""Read-only post-run checks and an evidence report derived from the frozen panels."""
import argparse
from collections import defaultdict
from itertools import combinations
from pathlib import Path
from .design import ROLES, panel
from .prepare import independent
from visibench.common import ROOT, records
from visibench.evaluation.storage import atomic, digest, read, write


def audit(path):
    panels={a:panel(path,a)[1] for a in ROLES}
    metadata={}
    for arm,rows in panels.items():
        used={r["image_sha256"] for r in rows}
        metadata[arm]=[r for r in records(path/arm/"images/manifest.jsonl") if r["image_sha256"] in used]
    archives={"development": ROOT/"testing/dataset/audit_index.jsonl",
              "v2 development":ROOT/"testing/v2_audit/dataset/manifest.jsonl"}
    for split in ("train","validation"):
        archives["smoke "+split]=ROOT/"experiments/smoke_test/data"/split/"manifest.jsonl"
    for other in sorted(path.parent.glob("*/freeze.json")):
        if other.parent.resolve()==path.resolve(): continue
        for role in ROLES:
            archives[other.parent.name+"/"+role]=other.parent/role/"images/manifest.jsonl"
    independent({**metadata,**{k:records(v) for k,v in archives.items()}})
    # Compare like-sized, like-labelled panels after normalizing out positive scale.
    shapes=defaultdict(list)
    pairs=0
    near=[]
    for role,items in metadata.items():
        for r in items:
            columns=sorted(tuple(map(float,col)) for col in r["series"].values())
            values=[v for col in columns for v in col]
            scale=max(map(abs,values)) or 1
            normalized=[v/scale for v in values]
            key=(r["semantic_domain"],tuple(r["categories"]),tuple(map(len,columns)))
            for prior,sha,vec in shapes[key]:
                if prior==role: continue
                pairs+=1
                if max(abs(a-b) for a,b in zip(vec,normalized))<=.02:
                    near.append([prior,sha,role,r["image_sha256"]])
            shapes[key].append((role,r["image_sha256"],normalized))
    report=dict(exact_overlap=0,shape_pairs_checked=pairs,shape_matches=near,
                rule="Same domain, ordered categories and column lengths; maximum scaled point distance <= 0.02")
    write(path/"leakage_audit.json",report)
    spec=read(path/"protocol.json")
    result=read(path/"comparison/results.json")
    lines=["# Controlled SmolVLM pilot","",f"Frozen protocol SHA-256 `{digest(path/'protocol.json')}`.",
           "", "## Diagnostic evidence","", "| Reasoning category | Correct | Wilson 95% interval |",
           "|---|---:|---:|"]
    for k,v in spec["diagnosis"].items():
        lines.append(f"| {k} | {v['correct']}/{v['n']} | {v['lower']:.1%}–{v['upper']:.1%} |")
    lines+=["","## Training and verification","","| Arm | Examples | Updates | Step losses | Validation mean loss | Optimizer time | Peak allocated / reserved |","|---|---:|---:|---|---:|---:|---:|"]
    for arm in ("general","targeted"):
        folder=path/"runs"/arm
        v=read(folder/"verification.json")
        conf=read(folder/"training_config.json")
        history=records(folder/"training_history.jsonl")
        if (v["adapter_digest_before"]==v["adapter_digest_after"] or v["frozen_digest_before"]!=v["frozen_digest_after"]
                or digest(folder/"adapter/adapter_model.safetensors")!=v["weights_sha256"]):
            raise ValueError("Weight verification failed")
        losses=", ".join(f"{r['loss']:.3f}" for r in history)
        peak=max(v["peak_forward_allocated"],v["peak_backward_allocated"])
        lines.append(f"| {arm} | {len(panels[arm])} | {len(history)} | {losses} | {v['validation_example_mean_loss']:.3f} | {v['train_seconds']:.2f} s | {peak/2**30:.2f} / {v['peak_reserved']/2**30:.2f} GiB |")
    lines+=["",f"Each arm trained {conf['trainable_params']:,} of {conf['total_params']:,} parameters. Both frozen-weight checks passed. Each saved adapter was reloaded for held-out inference.",
            "", "## Frozen held-out results","", "| Model | Correct | Accuracy | Median latency |","|---|---:|---:|---:|"]
    for k,data in result["models"].items():
        v=data["overall"]
        lines.append(f"| {k} | {v['correct']}/{v['n']} | {v['accuracy']:.1%} | {v['median_seconds']:.3f} s |")
    for k,v in result["pairs"].items():
        lines+=["",f"{k} gained {v['gained']} and lost {v['lost']} correct answers ({v['change_pp']:+.2f} percentage points, exact paired p = {v['exact_mcnemar_p']:.3f})."]
    decision=path/"selection/decision.json"
    validation_note="Validation loss was recorded on eight examples with fixed settings."
    if decision.is_file():
        choice=read(decision)
        validation_note=f"Learning rate {choice['selected_lr']} was selected on eight validation images. Candidate rates {choice['rates']} yielded one-step losses {choice['validation_losses']}. Each final arm trained from the original pretrained weights."
    lines+=["","## Scope","",f"Across arms, {pairs} image pair(s) met the near-duplicate screening criteria. {len(near)} matched the similarity threshold. Exact image and structured-value checks also covered both prior development sets and the smoke-training splits.",
            "", validation_note+" One optimizer seed and one epoch per final arm constrain inference. Training and held-out tasks use the same synthetic template family. Results reflect the entire curriculum, including its difficulty mix.",
            "", "The frozen protocol contains the full dataset composition. Per-question predictions, task hashes, generation settings, paired breakdowns and adapter checksums are in the comparison and runs directories."]
    atomic(path/"REPORT.md","\n".join(lines)+"\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("study",type=Path)
    audit(parser.parse_args().study)

