# Phase 4 engineering report

Base SmolVLM and its saved feasibility adapter each scored 31/100 on the same diagnostic panel. The paired accuracy change was +0.00 percentage points. 5 raw responses changed. All scoring statuses were stable.

The prior smoke logs were imported on CPU. Base scored 3/12 and adapted scored 3/12. Their images were excluded from the live evaluation.

The live panel contains 100 distinct images, 25 per visual type. Question difficulties were {'easy': 35, 'hard': 29, 'medium': 36}. The dataset fingerprint is `82da0f47d69cf95028a126df9292da554ad5f83c078ac55e73c307c53409d4a6`. Exact ordered IDs and image hashes are in the [base manifest](../diagnostic_base/experiment.json).

Model revision `753c1752602b5e739af7a7fa6947a635051897a3`. Both passes used the same prompt, processor, greedy 24-token generation, batch size 1 and seed 42. Scorer version 1.0.2.

| Metric | Base | Adapted |
| --- | ---: | ---: |
| count | 100 | 100 |
| correct | 31 | 31 |
| incorrect | 65 | 65 |
| invalid | 4 | 4 |
| failed_inference | 0 | 0 |
| overall_accuracy | 0.3100 | 0.3100 |
| parsed_accuracy | 0.3229 | 0.3229 |
| validity_rate | 0.9600 | 0.9600 |
| failure_rate | 0.0000 | 0.0000 |
| latency_mean | 0.5984 | 0.5341 |
| latency_median | 0.4504 | 0.4732 |
| latency_p95 | 0.6251 | 0.7082 |
| inference_seconds | 59.8360 | 53.4087 |

Rates are fractions. Latencies are seconds and include the first request. Inference totals exclude model loading and source validation.

| Question category | Samples | Base correct | Adapted correct |
| --- | ---: | ---: | ---: |
| arithmetic | 16 | 0 | 0 |
| comparison | 20 | 14 | 14 |
| extraction | 17 | 13 | 13 |
| multi_step | 16 | 0 | 0 |
| ratios_percentages | 16 | 0 | 0 |
| trend | 15 | 4 | 4 |

## Scoring examples

- **Correct** — How does Catalog behave from left to right? Choose one: strictly increasing, strictly decreasing, constant, or mixed (all other patterns). Response ` Mixed.`. Verified answer `mixed`.
- **Incorrect** — For Building A, which is larger, May or November? Response ` May.`. Verified answer `November`.
- **Unparseable** — Between which adjacent categories does Class A rise the most? Give the two labels in left-to-right order. Response ` History.`. Verified answer `['English', 'Geography']`.

## Implementation and verification

Created the evaluation CLI and six modules for scoring, metrics, selection, storage, inference and comparison. Added CPU and GPU tests and the command guide. Modified the existing local model adapter for configurable continuation length, beams and padded GPU batches. Updated the repository README.

Created files: `visibench/evaluate.py`, `visibench/evaluation/{scoring,metrics,panel,storage,runner,comparison,test_gpu}.py`, `tests/test_evaluation.py`, and `visibench/EVALUATION.md`. Modified `visibench/models/adapter.py` and `README.md`. Results are under `experiments/{smoke_scored_base,smoke_scored_adapted,smoke_scored_comparison,diagnostic_base,diagnostic_adapted,comparison}`.

The repository suite passed 116 tests in 11.21 seconds. The ML suite passed four tests in 30.00 seconds, including real GPU batched beam generation. Total 120 passed, zero skipped. Integrity checks matched the scored CSV and JSONL row counts, raw journal hashes, paired panel identity, quotas, disjoint smoke images and scorer version.

The CPU scorer covers integer, decimal, percent, percentage-point, currency, fraction, ratio, categorical, boolean, multiple-choice and ordered sequence answers. The parser uses registered units, explicit answer markers and conservative normalization. Unrecognized phrasing can reduce parsed coverage. The local runner records adapter timeouts but has no external CUDA watchdog. Diagnostic performance on this panel does not establish held-out accuracy.

[Exact PowerShell commands and scoring policy](../../visibench/EVALUATION.md) · [Per-sample comparison](per_sample_comparison.csv) · [Base breakdowns](../diagnostic_base/breakdowns.json) · [Adapted breakdowns](../diagnostic_adapted/breakdowns.json)
