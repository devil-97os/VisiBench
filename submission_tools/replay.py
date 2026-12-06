"""Verify and rescore only the sealed historical panel shipped with the submission."""
from pathlib import Path
import json

from visibench.common import ROOT, records
from visibench.evaluation.scoring import score, VERSION
from visibench.evaluation.storage import digest
from visibench.evaluation.metrics import summarize, breakdown

BUNDLE = ROOT / "submission/model_evaluation"


def replay():
    seal = json.loads(Path(__file__).with_name("recorded_checksums.json").read_text())
    for name, checksum in seal["files"].items():
        if digest(BUNDLE / name) != checksum:
            raise ValueError(f"Historical file checksum mismatch: {name}")
    tasks = {r["sample_id"]: r for r in records(BUNDLE / "original_tasks.jsonl")}
    for task in tasks.values():
        if digest(BUNDLE / task["image_path"]) != task["image_sha256"]:
            raise ValueError("Historical image checksum mismatch")
    findings = json.loads((BUNDLE / "findings.json").read_text())
    runs = {}
    for model, metadata in findings.items():
        if metadata["scorer"] != VERSION or metadata["dataset_fingerprint"] != seal["dataset_fingerprint"]:
            raise ValueError("Historical scoring protocol mismatch")
        rows = records(BUNDLE / (model.replace(" ", "_") + ".jsonl"))
        if [r["sample_id"] for r in rows] != list(tasks)[:len(rows)] or len(rows) != metadata["completed"]:
            raise ValueError("Historical sample selection mismatch")
        for row in rows:
            task = tasks[row["sample_id"]]
            if any(task[k] != row[k] for k in ("question", "answer", "image_sha256")):
                raise ValueError("Historical task mismatch")
            result = score(task, row["raw_response"], row["error_type"], row["error_type"])
            if result["status"] != row["status"] or result["correct"] != row["correct"]:
                raise ValueError(f"Historical score mismatch: {model} {row['sample_id']}")
            row.update(answer_type=task["answer_type"], answer_unit=task["answer_unit"],
                       dataset_fingerprint=metadata["dataset_fingerprint"])
        runs[model] = rows
    return tasks, runs


if __name__ == "__main__":
    _, runs = replay()
    print(json.dumps({model: {"mode": "recorded historical inference", "metrics": summarize(rows),
                              "breakdowns": breakdown(rows)} for model, rows in runs.items()}))
