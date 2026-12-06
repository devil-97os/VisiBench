"""Populate read-only dashboard inputs from the verified public submission bundle."""
import os
from visibench.common import ROOT
from visibench.evaluation.storage import lines
from submission_tools.replay import BUNDLE, replay
from api.analytics import RUNS


def prepare():
    tasks, runs = replay()
    dataset = ROOT / "testing/dataset"
    questions = ROOT / "testing/questions"
    dataset.mkdir(parents=True)
    questions.mkdir()
    (dataset / "images").mkdir()
    for row in tasks.values():
        image = BUNDLE / row["image_path"]
        dest = dataset / "images" / image.name
        if not dest.exists():
            os.link(image, dest)
        row["image_path"] = "../dataset/images/" + image.name
    lines(questions / "questions.jsonl", list(tasks.values()))
    names = {"smol_base": "SmolVLM base", "smol_adapted": "SmolVLM adapted",
             "qwen": "Qwen local", "gemini": "Gemini", "groq": "Groq"}
    for spec in RUNS:
        target = ROOT / "experiments" / spec["folder"]
        target.mkdir(parents=True)
        lines(target / spec["file"], runs[names[spec["id"]]])


if __name__ == "__main__":
    prepare()
