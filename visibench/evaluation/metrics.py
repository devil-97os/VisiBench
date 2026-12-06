"""Metrics over scheduled questions. All rates are fractions."""
from collections import Counter, defaultdict
from math import ceil
from statistics import mean, median

AXES = ("visual_type", "visual_subtype", "question_category", "question_difficulty",
        "visual_complexity", "semantic_domain", "template_id")
VALID = {"correct", "incorrect"}
FAILURES = {"inference_failure", "timeout"}
LOW_SUPPORT = 10


def summarize(rows):
    counts = Counter(row["status"] for row in rows)
    n = len(rows)
    valid = sum(counts[k] for k in VALID)
    failures = sum(counts[k] for k in FAILURES)
    latency = sorted(r["latency_seconds"] for r in rows if r["latency_seconds"] is not None)
    return dict(count=n, correct=counts["correct"], incorrect=counts["incorrect"],
                invalid=n-valid-failures, failed_inference=failures, statuses=dict(sorted(counts.items())),
                overall_accuracy=counts["correct"]/n if n else None,
                parsed_accuracy=counts["correct"]/valid if valid else None,
                validity_rate=valid/n if n else None, failure_rate=failures/n if n else None,
                invalid_response_rate=(n-valid-failures)/n if n else None,
                latency_count=len(latency), latency_mean=mean(latency) if latency else None,
                latency_median=median(latency) if latency else None,
                latency_p95=latency[ceil(.95*len(latency))-1] if latency else None,
                inference_seconds=sum(r.get("inference_seconds",r["latency_seconds"]) or 0 for r in rows),
                low_support=n<LOW_SUPPORT)


def breakdown(rows):
    result = {}
    for axis in (*AXES, "visual_type+question_category"):
        groups = defaultdict(list)
        for row in rows:
            groups[" / ".join(row[key] for key in axis.split("+"))].append(row)
        result[axis] = {k:summarize(v) for k,v in sorted(groups.items())}
    return result

