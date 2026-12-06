# Diagnostic model evaluation

Run commands from `F:\AI` in PowerShell. The existing ML virtual environment performs inference. The existing dataset environment validates the questions by replaying their source images and can score and compare runs on CPU. Use a new output directory for each new inference run.

## Reproduce the panel

The Phase 3 imports read existing responses. Their experiment timestamps describe import and scoring. Their inference latencies come from the original GPU records.

```powershell
Set-Location F:\AI
$cpu = ".\.venv\Scripts\python.exe"
$gpu = ".\.venv-ml\Scripts\python.exe"

& $cpu -m visibench.evaluate import-smoke --dataset testing/questions --output experiments/replay_smoke_base
& $cpu -m visibench.evaluate import-smoke --dataset testing/questions --adapted --output experiments/replay_smoke_adapted
& $cpu -m visibench.evaluate compare --base experiments/replay_smoke_base --adapted experiments/replay_smoke_adapted --output experiments/replay_smoke_comparison

& $gpu -m visibench.evaluate run --dataset testing/questions --model smolvlm-500m --count 100 --seed 42 --exclude-images-from experiments/smoke_scored_base --output experiments/replay_base
& $gpu -m visibench.evaluate run --dataset testing/questions --model smolvlm-500m --adapter experiments/smoke_test/adapter --count 100 --seed 42 --exclude-images-from experiments/smoke_scored_base --output experiments/replay_adapted
& $gpu -m visibench.evaluate run --resume experiments/replay_base
& $cpu -m visibench.evaluate rescore --input experiments/replay_base
& $cpu -m visibench.evaluate compare --base experiments/replay_base --adapted experiments/replay_adapted --output experiments/replay_comparison
```

Omit `--count` to evaluate every eligible diagnostic question. Repeat `--visual-type`, `--category`, or `--difficulty` to include multiple values within a filter. Filters combine across dimensions. A seeded subset favors new images, balances visual types, then favors underrepresented categories and difficulties. The selection uses sample IDs and strata without consulting answers or predictions. The manifest lists every scheduled ID and image SHA-256.

`--max-new-tokens` defaults to 24, `--num-beams` to 1 and `--batch-size` to 1. The adapter uses deterministic greedy or beam decoding and the official multimodal chat template with the instruction “Give only the answer requested.” A larger batch uses left padding and one GPU generation call. Failed batches retry individual requests and retain the batch error. Latency for a successful batched request includes the entire batch call. Total inference seconds counts each batch once and includes failed attempts. Model loading and dataset validation are outside these timers.

## Integrity and recovery

The runner verifies the canonical QA export, the separate public inference export, and the actual image bytes. Only the image and question cross the adapter boundary. The experiment manifest seals the panel, QA and inference-export checksums, model revision, adapter weights and configuration hashes, processor, template, decoding settings, seed and software environment. The pinned model cache and original dataset interpreter must exist locally.

Each completed request is appended and flushed to `raw_predictions.jsonl`. An OS lock excludes concurrent writers. Resume accepts the saved configuration only, checks it against the current environment and source data, and continues at the first uncommitted sample. It can discard a torn final journal line. Corruption in a completed journal fails verification. Recorded failures remain in the denominator. CPU rescoring checks the source and raw journal, then regenerates scored JSONL, CSV, summaries and reports. A comparison checks paired IDs, image hashes, questions, answer keys, scoring policies and scorer versions. A published comparison directory can be refreshed for the same pair of experiments.

## Scoring conventions

- The parser receives the response, answer type, and permitted choices. It never receives a candidate answer key. It prefers an explicit final answer; unresolved competing numbers and alternatives are ambiguous. Free-form derivations without a clear answer may be rejected.
- Numeric parsing uses exact rational arithmetic for decimals, exponents, fractions and ratios. The parsed numeric value in JSON is an exact rational string. The original text is also retained. Bare numeric answers inherit the requested unit. Explicit units must match or have a registered conversion. Currency amounts, percentages and percentage points remain distinct. Supported conversions include g/kg, Wh/kWh, cm/mm and USD/thousands of USD.
- The dataset supplies the absolute or relative tolerance. A rounded key uses the dataset’s declared precision. Equivalent trailing zeros are optional. Excess nonzero precision fails an explicit rounding requirement. Relative tolerance is multiplied by the magnitude of the key.
- Categorical scoring uses conservative normalization and explicit aliases. Boolean answers support yes/no and true/false. Choices support declared text or a letter in listed order. The existing direction template defines its four choices in the question. Ordered sequences support JSON lists, arrows, comma separators or “to”. The parser preserves order.
- Overall accuracy divides by every scheduled sample. Parsed accuracy divides by correct plus incorrect responses. Invalid responses include empty, refusal, ambiguous and unparseable outputs. Inference errors and timeouts are a separate count. Category counts under ten carry a low-support flag. P95 latency uses nearest rank.
- Timeout exceptions from an adapter are recorded. The local runner has no hard deadline for a stalled CUDA kernel. The English parser does not grade unrestricted paraphrases, and the diagnostic comparison supplies no estimate of held-out accuracy.

## Files and tests

The command entry point is `visibench/evaluate.py`. The `visibench/evaluation` modules separate panel validation and selection, inference and resume, parsing and scoring, aggregation, paired comparisons, and storage. The existing SmolVLM adapter handles GPU loading and generation. The model-independent runner entry point, `execute(engine, out, spec)`, accepts a loaded adapter implementing `predict_batch`.

Each evaluation directory contains `experiment.json`, `inference_inputs.jsonl`, `raw_predictions.jsonl`, `predictions.jsonl`, `predictions.csv`, `metrics.json`, `breakdowns.json` and `report.md`. The paired comparison contains the per-sample CSV, category CSV, comparison JSON and Markdown report.

```powershell
& $cpu -m pytest tests -q
& $gpu -m pytest visibench/adapt/test_smoke.py visibench/evaluation/test_gpu.py -q
```

