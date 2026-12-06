"""Descriptive diagnostic analysis with support-aware ranking."""
from collections import Counter, defaultdict
from math import sqrt
from statistics import median
from visibench.evaluation.multimodel import RUNS, BASE, completed, load_compatible

AXES = ("visual_type", "visual_subtype", "question_category", "question_difficulty",
        "visual_complexity", "semantic_domain", "template_id")


def summary(rows):
    n = len(rows)
    hits = sum(bool(r["correct"]) for r in rows)
    p = hits / n
    z = 1.96
    center = p + z*z/(2*n)
    width = z*sqrt(p*(1-p)/n + z*z/(4*n*n))
    divisor = 1+z*z/n
    times = [r["latency_seconds"] for r in rows if r.get("latency_seconds") is not None]
    return dict(n=n, correct=hits, accuracy=p, lower=(center-width)/divisor,
                upper=(center+width)/divisor, median_seconds=median(times) if times else None)


def failure(row):
    status = row["status"]
    error = str(row.get("error") or "").lower()
    if "out of memory" in error: return "GPU memory error"
    if "timeout" in error or status=="timeout": return "timeout"
    if status=="incorrect" and row.get("reason") in ("requested ratio format differs","answer exceeds requested decimal precision"):
        return "answer format mismatch"
    if status=="incorrect" and row.get("answer_type") in ("integer","decimal","numeric","ratio"):
        return "numerical mismatch" if row.get("reason") in ("answer differs","outside declared tolerance") else row.get("reason",status)
    return status


def analyze(model="SmolVLM base"):
    import os
    if os.environ.get("VISIBENCH_RECORDED_PANEL") == "1":
        from submission_tools.replay import replay
        base, runs = replay()
        rows = runs[model]
    else:
        ref, base = completed(BASE)
        rows = list(load_compatible(RUNS[model], ref["protocol"], base).values())
    groups = {}
    for axis in (*AXES, "heatmap"):
        bins = defaultdict(list)
        for row in rows:
            key = row[axis] if axis!="heatmap" else row["visual_type"]+" / "+row["question_category"]
            bins[key].append(row)
        groups[axis] = {k:summary(v) for k,v in sorted(bins.items())}
    ranked = sorted((k for k,v in groups["question_category"].items() if v["n"]>=8),
                    key=lambda k:groups["question_category"][k]["upper"])
    misses = [dict(sample_id=r["sample_id"], question=r["question"], reason=failure(r),
                   response=r["raw_response"], answer=r["answer"]) for r in rows if not r["correct"]]
    return dict(model=model,overall=summary(rows),groups=groups, ranked=ranked, failures=misses,
                outcomes=dict(Counter(failure(r) for r in rows)), scheduled=len(base))

