"""Paths and serialization shared by the local feasibility commands."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXP = ROOT / "experiments" / "smoke_test"
MODEL = "HuggingFaceTB/SmolVLM-500M-Instruct"
REV = "753c1752602b5e739af7a7fa6947a635051897a3"
CACHE = ROOT / ".model-cache" / REV


def dump(name, data):
    EXP.mkdir(parents=True, exist_ok=True)
    path = EXP / name
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, allow_nan=False), encoding="utf-8")
    tmp.replace(path)


def read(name):
    return json.loads((EXP / name).read_text(encoding="utf-8"))


def records(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def append(name, data):
    with (EXP / name).open("a", encoding="utf-8") as f:
        f.write(json.dumps(data, ensure_ascii=False, allow_nan=False) + "\n")

