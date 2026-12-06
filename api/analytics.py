from pathlib import Path
from collections import defaultdict
from statistics import mean, median
from datetime import datetime, timezone
import json
import math


ROOT = Path(__file__).resolve().parent.parent

RUNS = [
    {
        "id": "gemini",
        "name": "Gemini 3.5 Flash Lite",
        "folder": "gemini_diagnostic",
        "file": "accepted.jsonl",
        "provider": "Google",
        "color": "#b9a5ef",
        "expected": 100,
    },
    {
        "id": "groq",
        "name": "Groq Qwen 27B",
        "folder": "groq_diagnostic",
        "file": "accepted.jsonl",
        "provider": "Groq",
        "color": "#e2c1a8",
        "expected": 100,
    },
    {
        "id": "qwen",
        "name": "Qwen3-VL 4B",
        "folder": "ollama_qwen_assessment",
        "file": "predictions.jsonl",
        "provider": "Ollama",
        "color": "#98c9d7",
        "expected": 100,
    },
    {
        "id": "smol_base",
        "name": "SmolVLM Base",
        "folder": "diagnostic_base",
        "file": "predictions.jsonl",
        "provider": "PyTorch",
        "color": "#f3a8cb",
        "expected": 100,
    },
    {
        "id": "smol_adapted",
        "name": "SmolVLM Adapted",
        "folder": "diagnostic_adapted",
        "file": "predictions.jsonl",
        "provider": "PyTorch + LoRA",
        "color": "#86c9a5",
        "expected": 100,
    },
]


def read_records(path: Path):
    records = {}

    if not path.exists():
        return []

    with path.open("rb") as file:
        for line in file:
            if not line.endswith(b"\n"):
                continue

            try:
                row = json.loads(line)

                if isinstance(row, dict) and row.get("sample_id"):
                    records[row["sample_id"]] = row

            except (ValueError, UnicodeDecodeError):
                continue

    return list(records.values())


def is_correct(row):
    return row.get("correct") is True


def percentage(correct, total):
    return round(correct / total * 100, 2) if total else None


def breakdown(records, field):
    groups = defaultdict(list)

    for row in records:
        groups[str(row.get(field) or "unknown")].append(row)

    results = []

    for name, rows in sorted(groups.items()):
        correct = sum(is_correct(row) for row in rows)

        results.append({
            "name": name,
            "total": len(rows),
            "correct": correct,
            "accuracy": percentage(correct, len(rows)),
        })

    return results


def sample_identity(row):
    return (
        row.get("dataset_fingerprint"),
        row.get("sample_id"),
        row.get("image_sha256"),
        row.get("question"),
        str(row.get("answer")),
    )


def get_analytics():
    models = []
    records_by_model = {}

    for run in RUNS:
        path = (
            ROOT
            / "experiments"
            / run["folder"]
            / run["file"]
        )

        records = read_records(path)
        records_by_model[run["id"]] = records

        total = len(records)
        correct = sum(is_correct(row) for row in records)

        latencies = [
            row["latency_seconds"]
            for row in records
            if isinstance(row.get("latency_seconds"), (int, float))
            and math.isfinite(row["latency_seconds"])
            and row["latency_seconds"] >= 0
        ]

        models.append({
            "id": run["id"],
            "name": run["name"],
            "provider": run["provider"],
            "color": run["color"],
            "available": path.exists(),
            "completed": total,
            "expected": run["expected"],
            "correct": correct,
            "incorrect": total - correct,
            "completed_accuracy": percentage(correct, total),
            "accuracy": (
                percentage(correct, total)
                if total == run["expected"]
                else None
            ),
            "progress": percentage(total, run["expected"]),
            "status": (
                "complete"
                if total == run["expected"]
                else "partial" if total else "pending"
            ),
            "mean_latency": (
                round(mean(latencies), 3)
                if latencies else None
            ),
            "median_latency": (
                round(median(latencies), 3)
                if latencies else None
            ),
            "difficulty": breakdown(
                records, "question_difficulty"
            ),
            "visual_type": breakdown(
                records, "visual_type"
            ),
            "category": breakdown(
                records, "question_category"
            ),
            "domain": breakdown(
                records, "semantic_domain"
            ),
        })

    # Fair comparison using identical tasks only.
    identity_sets = [
        {
            sample_identity(row)
            for row in records
            if all(
                row.get(field) is not None
                for field in (
                    "dataset_fingerprint",
                    "sample_id",
                    "image_sha256",
                    "question",
                    "answer",
                )
            )
        }
        for records in records_by_model.values()
    ]

    common = (
        set.intersection(*identity_sets)
        if identity_sets else set()
    )

    for model in models:
        shared_rows = [
            row
            for row in records_by_model[model["id"]]
            if sample_identity(row) in common
        ]

        model["shared_accuracy"] = percentage(
            sum(is_correct(row) for row in shared_rows),
            len(shared_rows),
        )

    return {
        "models": models,
        "total_predictions": sum(
            model["completed"] for model in models
        ),
        "expected_predictions": sum(
            model["expected"] for model in models
        ),
        "model_configurations": len(models),
        "completed_benchmarks": sum(
            model["status"] == "complete"
            for model in models
        ),
        "shared_sample_count": len(common),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
