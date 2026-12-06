from pathlib import Path
from datetime import datetime, timezone
import json

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from api.analytics import get_analytics


ROOT = Path(__file__).resolve().parent.parent
EXPERIMENTS = ROOT / "experiments"
TESTING = ROOT / "testing"

app = FastAPI(
    title="VisiBench API",
    description="Visual Intelligence Evaluation Laboratory",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["*"],
)


def read_jsonl(path: Path) -> list:
    """Read complete JSONL records without modifying the file."""

    if not path.is_file():
        return []

    records = []

    with path.open("rb") as file:
        for line in file:
            # Ignore an unfinished record during an active run.
            if not line.endswith(b"\n"):
                continue

            try:
                record = json.loads(line)

                if isinstance(record, dict):
                    records.append(record)

            except (json.JSONDecodeError, UnicodeDecodeError):
                continue

    return records


def read_json(path: Path):
    if not path.is_file():
        return None

    try:
        return json.loads(path.read_text(encoding="utf-8"))

    except (json.JSONDecodeError, OSError):
        return None


def relative_path(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


@app.get("/api/health")
def health():
    return {
        "status": "online",
        "service": "VisiBench API",
        "version": "0.1.0",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/api/dataset/generation-options")
def generation_options():
    from dataset_factory.config import TYPES, SIZES
    from dataset_factory.domains import DOMAINS
    from dataset_factory.style_engine import FAMILIES
    from dataset_factory.qa.calibration import PRESETS, TEMPLATES
    return dict(generator_versions=["0.1.2","2.0"],visual_types=list(TYPES),styles=list(FAMILIES),
                domains=list(DOMAINS),resolutions=list(SIZES),visual_complexity=["easy","medium","hard"],
                question_difficulty=["easy","medium","hard"],categories=sorted({t.category for t in TEMPLATES.values()}),
                presets={k:dict(zip(("easy","medium","hard"),v)) for k,v in PRESETS.items()},
                audit_defaults=dict(images=100,questions=300,image_seed=406001,question_seed=406002))


@app.get("/api/dataset/summary")
def dataset_summary():

    dataset = TESTING / "dataset"
    questions_file = TESTING / "questions" / "questions.jsonl"

    images = [
        path for path in dataset.rglob("*")
        if path.is_file()
        and path.suffix.lower() in {
            ".png", ".jpg", ".jpeg", ".webp"
        }
    ]

    questions = read_jsonl(questions_file)

    return {
        "generated_images": len({r["image_sha256"] for r in read_jsonl(dataset/"audit_index.jsonl")}) if (dataset/"audit_index.jsonl").exists() else len(images),
        "verified_questions": len(questions),
        "dataset_available": dataset.is_dir(),
        "questions_available": questions_file.is_file(),
    }


@app.get("/api/experiments")
def experiments():

    runs = {}

    for filename in ("predictions.jsonl", "accepted.jsonl"):
        for path in EXPERIMENTS.rglob(filename):

            folder = path.parent

            # Prefer the live journal over exported predictions.
            if folder in runs and filename != "accepted.jsonl":
                continue

            runs[folder] = path

    results = []

    for folder, path in sorted(
        runs.items(), key=lambda item: str(item[0])
    ):
        records = read_jsonl(path)
        metrics = read_json(folder / "metrics.json")

        first = records[0] if records else {}

        results.append({
            "experiment": relative_path(folder),
            "source": relative_path(path),
            "completed_predictions": len(records),
            "model_id": first.get("model_id"),
            "available_fields": sorted(first.keys()),
            "metrics_available": metrics is not None,
            "last_modified": datetime.fromtimestamp(
                path.stat().st_mtime,
                timezone.utc
            ).isoformat(),
        })

    return {
        "count": len(results),
        "experiments": results,
    }


@app.get("/api/overview")
def overview():

    dataset = dataset_summary()
    runs = experiments()

    return {
        **dataset,
        "model_predictions": sum(
            run["completed_predictions"]
            for run in runs["experiments"]
        ),
        "evaluation_models": len({
            run["model_id"]
            for run in runs["experiments"]
            if run["model_id"]
        }),
        "experiments": runs["experiments"],
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/api/analytics")
def analytics():
    return get_analytics()

from api.explorer import router as explorer_router
app.include_router(explorer_router)
from api.studio import router as studio_router
app.include_router(studio_router)

from api.adaptation import router as adaptation_router
app.include_router(adaptation_router)
