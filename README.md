# VisiBench

**A reproducible test bench for enterprise visual intelligence.** VisiBench measures how reliably vision-language models read charts and tables from the kinds of reports used in business, finance and operations. Every generated task has a structured source and a verified reference answer. A model sees the visual and the question.

## Judge quickstart

```sh
docker build -t visibench:judge .
docker run --rm --network none -v visibench-output:/app/output visibench:judge demo
docker run --rm --network none --entrypoint python visibench:judge -m submission_tools.replay
```

The demo generates fresh tasks, verifies answers and exports a ZIP. Replay scores historical responses against their original tasks. Both commands run offline after the build. [Submission checklist](submission/RELEASE.md) · [Sample package](submission/sample_tasks_question_images/demo-2c88fe7b6ecb/tasks.zip)

![VisiBench diagnostic overview](submission/demo/frames/overview.png)

## How it works

```mermaid
flowchart LR
  G[Seeded bar, line, pie or table] --> Q[Eligible question template]
  Q --> V[Independent answer verification]
  V --> E[Model inference and frozen scorer]
  E --> C[Capability analysis]
  C --> T[Independent training tasks]
  T --> A[Optional LoRA adaptation]
  A --> H[Paired held-out evaluation]
```

```mermaid
flowchart TD
  UI[Production React application] --> API[FastAPI]
  API --> F[Dataset Factory]
  API --> P[AI Playground]
  API --> R[Recorded experiments and adaptation]
  P --> L[Local models]
  P --> C[Optional cloud providers]
  J[Offline judge CLI] --> F2[Shared Python generators and validators]
  F --> F2
```

The six capabilities are extraction, comparison, arithmetic, ratios and percentages, trend interpretation, and multi-step reasoning. The visual families are bars, lines, pies and tables. Task-specific question images append the question below the visual. Reference answers remain in separate records.

## Measured findings

| Historical diagnostic model | Correct / evaluated | Median latency |
|---|---:|---:|
| SmolVLM base | 31 / 100 | 0.45 s |
| SmolVLM smoke adapter | 31 / 100 | 0.47 s |
| Qwen3-VL 4B Q4_K_M | 57 / 100 | 0.78 s |
| Gemini | 67 / 100 | 2.07 s |
| Groq-hosted Qwen, partial run | 34 / 57 | 0.45 s |

The latest Docker pilot scored 3/16 for base, general and targeted models, with zero changed correctness decisions. In a separate table comparison, SmolVLM returned a number when the verified answer was the column name **Catalog**. Host Ollama returned the correct name. These studies use synthetic tasks and small panels. Performance on real enterprise documents remains an open question. [Recorded findings](submission/model_evaluation/findings.md) · [Docker study](submission/validation_evidence/full-app/report.md)

![Dataset Factory](submission/demo/frames/factory.png)


## Launch the full production application on Windows

Start Docker Desktop in Linux container mode and run this command from the project root in PowerShell.

```powershell
.\deploy\start-full.ps1 gpu
```

Open [VisiBench](http://localhost:8080). The command builds the Linux CUDA backend and production frontend, checks Docker GPU access and starts the services. Use `.\deploy\start-full.ps1 cpu` for CPU inference. Training requires CUDA. The initial build uses the network for software dependencies. Both profiles reuse the repository’s existing model cache and adapters. New training studies persist under `adaptation/`. Factory and Playground jobs persist in the Compose interactive volume.

The backend mounts the project’s optional credential file read-only when both recorded provider configurations are present. Confirm free-plan access in Playground before explicitly requesting cloud inference. Host Ollama must be reachable from Docker at `host.docker.internal`. Run updated native and Docker workers to share the GPU and quota locks. After an abrupt shutdown a `.visibench-active` directory may block work. Confirm that all workers using that resource have stopped before removing the stale marker.

## Run the judge demonstration

From the repository root with Docker running in Linux container mode:

```sh
docker build -t visibench:judge .
docker run --rm --network none -v visibench-output:/app/output visibench:judge demo
```

The second command generates fresh charts, tables and independently verified questions. It prints the run directory and task count. Each run creates a separate package in the named volume. The smoke preset uses eight images. Use `demo --preset standard` for forty. Only the initial build needs access to dependency registries.

Each newly verified task has a separate PNG under `qa/question_images/` in the judge package. Open `task_preview.png` for an overview or look up an individual file using `question_image_path` in `qa/questions.jsonl` or `qa/inspection.csv`. The original visual is identified by `image_path`. Both paths are relative to the QA directory. The question PNG extends the canvas below the raw visual and prints only the verified question. The accompanying records and inspection ZIP contain ground truth for judges and must stay outside inference inputs.

[Question-image sample ZIP](submission/sample_tasks_question_images/demo-2c88fe7b6ecb/tasks.zip) · [Contact sheet](submission/sample_tasks_question_images/demo-2c88fe7b6ecb/task_preview.png)

Training conversations, AI Playground inference and default model evaluations continue to use the raw image. Dataset Factory previews the question PNG when available. The Playground preview toggle is display-only and custom questions use the raw visual. For an explicitly separate local diagnostic run, add `--image-mode question` to `python -m visibench.evaluate run`. The model still receives the same public question as text. Selection uses the raw-image identity and the evaluation panel records the actual input image hash. Older tasks support raw mode without migration. Regenerating a new-format QA manifest gives it a new dataset fingerprint.

To launch the production web application after building the judge image:

```sh
docker compose build
docker compose up -d
```

Open **http://127.0.0.1:8080**. The dashboard opens recorded diagnostic predictions. Dataset Factory generates new interactive tasks in a persistent volume. The application works without cloud keys or local weights.

[Judge instructions, validation commands, downloadable sample, model mounts and measured results](submission/validation_evidence/docker-verification.md)


For the local GPU LoRA feasibility experiment, see the [Windows and Ubuntu commands](visibench/LOCAL_TRAINING.md) and [measured experiment results](experiments/smoke_test/feasibility_report.md).

VisiBench creates deterministic, fictional chart and table images with structured JSON metadata for visual reasoning research. It uses local procedural drawing only; it does not call APIs or use pretrained models. Generated values are synthetic and must not be interpreted as real statistics.

## Install

Python 3.10+ is recommended. From the repository root:

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## Generate

For one randomly selected chart or table, run `run.bat` on Windows or `bash run.sh` on Ubuntu/macOS. Each run creates a new folder under `datasets/random/` and prints the image and metadata locations. You can also run `python run.py` from the project root.

```bash
python -m dataset_factory.cli generate --count 100 --type mixed --seed 42 --output datasets/demo
python -m dataset_factory.cli generate --count 200 --type bar --difficulty medium --seed 123 --split train --output datasets/train
python -m dataset_factory.cli generate --count 100 --type mixed --split benchmark --seed 2026 --output datasets/benchmark
python -m dataset_factory.cli generate --config configs/generation.yaml
python -m dataset_factory.cli validate --input datasets/demo
```

The mixed type is selected evenly over a generation run. Use `--resolution 1280x720` (supported presets include 512x512, 768x512, 512x768, 768x768, 1024x768, 1024x1024 and 1280x720). PNG is the default; JPEG and WebP are also supported. Output directories containing files are protected unless `--overwrite` is passed. Benchmark files are never overwritten implicitly.

## Visuals and data

Four generators provide vertical/horizontal/grouped/stacked bars, multi-series line charts, solid standard and exploded pies and tabular reports. Fictional semantic templates span business, finance, weather, education, sports, transport, healthcare, agriculture, energy, population, e-commerce, inventory, technology, environmental measures, web analytics, manufacturing, and food. Easy, medium and hard complexity controls data density and series count; pass `--difficulty mixed` to choose deterministically per sample. Style families cover corporate, spreadsheet, academic, minimalist, dark dashboard, publication, presentation, infographic, and pastel looks.

Each `metadata/*.json` record and `manifest.jsonl` line includes the raw and displayed data, categories and series, labels and units, style, sample seeds, split, dimensions, hashes and a canonical content fingerprint. Pie records additionally preserve raw values and displayed rounded percentages. Independent seed streams are derived from master seed, split and sample index so results do not depend on generation order. Reproduction is guaranteed only within the same generator version and compatible Matplotlib, Pillow, and font environment; raster output may vary across dependency or font versions.

The manifest-backed registry checks earlier sibling dataset manifests for exact canonical data and image duplicates. It catches exact data repeats even if their style differs. The generator performs bounded retries and reports failures rather than claiming a full count. `preview.png` is a contact sheet; `generation_report.json` records actual throughput and distributions.

Example contact sheet from the included demonstration run:

![VisiBench generated chart and table examples](datasets/demo/preview.png)

## Generate visual reasoning questions

Use a completed image dataset or the development audit index as input. The output directory contains the canonical questions and answers, a CSV for inspection, an inference-only JSONL file, split identities, and generation and rejection reports. Add `--conversational` for a supervised conversation export. These commands use the project environment from the repository root.

```powershell
.\.venv\Scripts\python.exe -m dataset_factory.cli questions --input testing/dataset --output testing/my_questions --seed 42 --questions-per-image 1
.\.venv\Scripts\python.exe -m dataset_factory.cli questions --input datasets/train --output datasets/train_qa --category arithmetic --visual-type table --difficulty hard --seed 123
.\.venv\Scripts\python.exe -m dataset_factory.cli validate-questions --input testing/my_questions
```

`--count` limits total questions. `--questions-per-image` sets a cap and defaults to one. Repeat `--category`, `--difficulty`, `--visual-type`, `--visual-subtype`, or `--domain` to allow several values. `--distribution` accepts a JSON object mapping any of `visual_type`, `visual_subtype`, `semantic_domain`, `question_category`, and `question_difficulty` to relative weights. For example, use `--count 100 --distribution '{"visual_type":{"bar":1,"line":1,"pie":1,"table":1}}'` in PowerShell 7 or Bash. Omitted or zero-weight members of a specified dimension are excluded. `--category-distribution` accepts the inner category weight object alone. Weights are selection targets subject to eligible images and the per-image cap. Consult `report.json` for achieved counts, deviations, and shortfalls. Exit code 2 indicates an unfilled count.

Existing source files stay in their original location. Resolve exported image paths relative to the QA directory. An existing QA output requires `--overwrite` and a benchmark QA output is protected. All QA producers in this project share a persistent split registry under `datasets/.qa_split_registry.json`. Use `VISIBENCH_QA_REGISTRY` to share one registry across separate checkouts. Keep that registry when moving a dataset for revalidation. See the [Phase 2 engineering report](testing/QA_ENGINEERING_REPORT.md) for the compatibility matrix, visibility rules, limitations, and measured development results.

## Diagnostic model evaluation

The versioned V2 factory includes three difficulty presets and a reproducible 100-image development audit. [V2 audit, previews and reproduction commands](testing/v2_audit/AUDIT.md) · [Free-tier cloud evaluation and offline comparisons](visibench/CLOUD_EVALUATION.md)

Evaluate the local base or LoRA-adapted SmolVLM, resume an interrupted run, or score saved predictions on CPU. [PowerShell commands and scoring policy](visibench/EVALUATION.md) · [Paired 100-image diagnostic results](experiments/comparison/report.md)

## Add a generator

Implement a `render_<type>(sample, path)` function using the helpers in `dataset_factory/generators/base.py`, then export it from `generators/__init__.py` and add the type to `config.TYPES`. Keep numeric data in `Sample.series` and put presentation choices in `Sample.style` so future consumers can calculate from metadata.

## Limitations

Layout validation currently checks image readability, dimensions, numeric consistency, and manifest paths; it does not run OCR or fully detect text collisions. Generation is single-process today even though a worker-count setting is reserved in the config. Table styling and content are intentionally compact; very large custom tables may require a larger image size. Fonts use Matplotlib's local fallback behavior and are not bundled.

## Capability Analysis and VisiBench Adapt

Open Capability Analysis to inspect recorded diagnostic predictions, support counts, Wilson intervals, latency and response outcomes. Select supported reasoning categories under SmolVLM base to prepare a new study. Use VisiBench Adapt to train a control or targeted adapter, monitor updates, cancel at an optimizer boundary and compare both full pilot arms against the base model. Successful adapters appear in AI Playground. A one-step demonstration uses a separate run directory.

From the project root, launch the application in two PowerShell terminals.

```powershell
Set-Location F:\AI
.\.venv\Scripts\python.exe -m uvicorn api.main:app --host 127.0.0.1 --port 8000
```

```powershell
Set-Location F:\AI\frontend
npm.cmd run dev -- --host 127.0.0.1 --port 5173
```

Open http://127.0.0.1:5173. Local research endpoints under `/api/studio/research` include `GET models`, `GET capabilities?model=SmolVLM%20base`, `POST designs`, `GET studies`, `GET studies/{id}`, and `POST studies/{id}/train`, `/cancel/{job}` and `/compare`. Mutation requests use the existing loopback and X-Visibench studio header checks. Poll the study endpoint for progress. Model discovery and diagnosis read historical evidence without executing inference.

The measured fixed pilot lives in `adaptation/pilot01`. The browser-created validation-selected pilot lives in `adaptation/study-4d2f0de7c1ea`. Each contains the data, frozen protocol, optimizer histories, adapter weight checks, raw per-question predictions and paired report. The scorer remains version 1.0.2. Evaluation of a completed study can replay its journal without new inference.

To reproduce the first design, use a fresh output directory. The default recipe uses 20 unique images for each training arm, eight shared validation images and 16 held-out images. The curriculum orders examples by question difficulty. Targeted selection reserves 12 focus examples, five general examples and three hard examples. Greedy selection balances visual types and discourages repeated templates, including those represented in prior smoke training. Equal diagnostic upper bounds are resolved in alphabetical order. The generator rejects infeasible mixtures.

```powershell
Set-Location F:\AI
$study = 'replays/fixed/pilot01'
.\.venv\Scripts\python.exe -m visibench.adapt.design $study --seed 547801
.\.venv-ml\Scripts\python.exe -m visibench.adapt.pilot $study general
.\.venv-ml\Scripts\python.exe -m visibench.adapt.pilot $study targeted
.\.venv-ml\Scripts\python.exe -m visibench.adapt.pilot $study evaluate
.\.venv\Scripts\python.exe -m visibench.adapt.audit $study
```

To reproduce validation-based selection, use a second fresh directory. One-update general-training candidates use the same seed and data. The rate yielding lower mean validation loss is frozen for both full arms. The held-out panel is opened for inference after training.

```powershell
$study = 'replays/validation/pilot01'
.\.venv\Scripts\python.exe -m visibench.adapt.design $study --seed 217278253 --focus arithmetic multi_step
.\.venv-ml\Scripts\python.exe -m visibench.adapt.validation_pilot $study
.\.venv\Scripts\python.exe -m visibench.adapt.audit $study
```

The near-duplicate audit checks matching category labels, domain and data dimensions for nearly proportional series. Exact image and numerical checks use the existing split identity logic. A deterministic replay of a previous seed deliberately recreates tasks. Keep replay copies outside the adaptation workspace when auditing independence across separate studies. Interrupted training preserves its journal and requires a new run identifier. A GPU lease serializes VisiBench model loads across evaluation, Playground and training. Other applications control their own GPU usage.


## Repository guide

| Directory | Responsibility |
|---|---|
| dataset_factory, configs | Deterministic rendering, task templates, eligibility rules and independent verification |
| visibench | Model adapters, scoring, capability analysis and training |
| api, frontend, deploy | FastAPI services, React production application and Docker profiles |
| testing, experiments, adaptation, scaled | Development datasets, recorded predictions and research evidence |
| submission, submission_tools | Judge artifacts, offline pipeline, historical replay and mutation harness |

For live SmolVLM inference, supply the pinned SmolVLM-500M-Instruct snapshot under `.model-cache/753c1752602b5e739af7a7fa6947a635051897a3/`. Local PEFT inference additionally requires matching adapter weights alongside the recorded adapter configuration. A fresh clone supports offline generation and recorded scoring without either set of weights. Further evaluation on real enterprise documents and larger independent panels would help establish how the measured capabilities transfer.
