# VisiBench
**From General-Purpose AI to Specialized Enterprise Visual Intelligence**

## What is VisiBench?

VisiBench generates charts and tables, writes questions about them, independently checks the answers, and measures how well vision-language models can read the results. Teams can inspect a model's mistakes, generate fresh training examples and test whether fine-tuning changes its performance.

## What problem are we solving?

A model can read a number correctly and still assign it to the wrong column. In a financial report or an operations dashboard, that can change a decision. Building enough examples by hand to measure these errors is slow, and another team may struggle to reproduce the evaluation. VisiBench keeps the visual, the displayed values, the question and the scoring evidence linked.

## What are we aiming to achieve?

Our long-term goal is to help organizations develop models for their own analytical work. A logistics team might prioritize trends across delivery routes, while a finance team might need accurate percentage-point comparisons. VisiBench already supports controlled experiments by industry, visual format, reasoning skill, difficulty and chart complexity. Real enterprise deployments and measurable accuracy gains from targeted adaptation remain future goals.

## Key features

- **Dataset Factory** creates seeded visual tasks with separate question images and verified answer records.
- **AI Playground and Experiment Explorer** make individual responses, latency, reference answers and scoring decisions inspectable.
- **Capability Analysis and VisiBench Adapt** link measured weaknesses to independent training data, genuine LoRA training and paired held-out evaluation.

## Visual formats and reasoning capabilities

| Visual families | Reasoning capabilities |
|---|---|
| Bar charts, line charts, pie charts and tables | Extraction, comparison, arithmetic, ratios and percentages, trend interpretation, and multi-step reasoning |

Question difficulty and visual complexity are independent. A simple table can support a demanding calculation. An unlabelled chart can support a comparison even when its exact values are too difficult to read.

## Generated visual tasks

![Four verified visual tasks with their questions printed below the charts and table](docs/assets/visual-tasks.webp)

Open the originals at full resolution: [Bar](submission/sample_tasks_question_images/demo-2c88fe7b6ecb/qa/question_images/cdc07551df1bb950c32463e431fb75863a45d08dd7af9f41909904a47ce4e1e2.png) � [Line](submission/sample_tasks_question_images/demo-2c88fe7b6ecb/qa/question_images/7f505dd23a655e0f9c22b8b1bc9f17b8fdbacdc428021daf66671fb35a96678a.png) � [Pie](submission/sample_tasks_question_images/demo-2c88fe7b6ecb/qa/question_images/6b8e53a0aacce900dfbf0ae7a37a3689123337ffe14d31fe1b5e5d2d1009147e.png) � [Table](submission/sample_tasks_question_images/demo-2c88fe7b6ecb/qa/question_images/83c970db6653dbcf1377e77fdbe77ba6b01280f5c3c36fab67b563bbf1d9f979.png). Each footer contains the associated question. Verified answers are stored separately. The [sample package](submission/sample_tasks_question_images/demo-2c88fe7b6ecb/tasks.zip) includes eight original visuals, 24 task-specific question images and machine-readable records.

## Inside the application

![Overview of recorded model performance and diagnostic coverage](docs/assets/screenshots/overview.webp)

Select a screenshot to inspect the production application at full resolution.

| Dataset Factory · question-image gallery | AI Playground · live, scored local prediction |
|---|---|
| [![Generated chart and table tasks](docs/assets/screenshots/factory.webp)](docs/assets/screenshots/factory.webp) | [![Local model response to a verified task](docs/assets/screenshots/playground.webp)](docs/assets/screenshots/playground.webp) |
| **Experiment Explorer · individual recorded responses** | **Capability Analysis · accuracy and support counts** |
| [![Inspecting a diagnostic prediction](docs/assets/screenshots/explorer.webp)](docs/assets/screenshots/explorer.webp) | [![Capability heatmap](docs/assets/screenshots/capabilities.webp)](docs/assets/screenshots/capabilities.webp) |
| **VisiBench Adapt · completed training and held-out comparison** | **Settings · workspace configuration and access to model controls** |
| [![Recorded LoRA pilot results](docs/assets/screenshots/adapt.webp)](docs/assets/screenshots/adapt.webp) | [![Local workspace settings](docs/assets/screenshots/settings.webp)](docs/assets/screenshots/settings.webp) |

## End-to-end workflow

```mermaid
flowchart LR
  Generate --> Verify --> Evaluate --> Diagnose --> Target --> Train --> R[Re-evaluate]
```

## System architecture

The React application calls a FastAPI backend. The backend and offline CLI share the Python generators, question verifiers and scoring engine. Model adapters receive the image, question and neutral formatting instructions. A separate scorer joins the prediction to its verified answer. Training and evaluation use independent splits. [Technical architecture and design decisions](submission/documentation/technical.md)

## What the experiments found

The original audit generated **200 visuals** and **500 verified development questions**. The fixed diagnostic panel contains 25 questions for each visual family. These are recorded inference results under the same scoring rules.

| Model | Correct / evaluated | Accuracy | Median latency |
|---|---:|---:|---:|
| SmolVLM-500M base | 31 / 100 | 31% | 0.45 s |
| SmolVLM-500M smoke adapter | 31 / 100 | 31% | 0.47 s |
| Qwen3-VL 4B Q4_K_M, Ollama | 57 / 100 | 57% | 0.78 s |
| Gemini | 67 / 100 | 67% | 2.07 s |
| Groq-hosted Qwen, partial evaluation | 34 / 57 | 59.6% of completed tasks | 0.45 s |

Groq completed a smaller set. Use the [common-subset results](submission/model_evaluation/common_observed_subset.json) for a direct comparison. On one table question asking which series was largest, SmolVLM returned a number, while Ollama returned the correct column name, **Catalog**. [Evaluation findings](submission/model_evaluation/findings.md)

Genuine GPU LoRA training changed the adapter weights and preserved the frozen base weights. After reload, base, general and targeted models each scored **3/16** in the Docker pilot. Two earlier held-out pilots also tied within their respective panels. Targeted training has yet to demonstrate a measurable held-out accuracy improvement. [Pilot evidence](submission/validation_evidence/full-app/report.md)

## Docker quickstart

From the repository root, build once and run the offline judge:

```sh
docker build -t visibench:judge .
docker run --rm --network none -v visibench-output:/app/output visibench:judge demo
docker run --rm --network none --entrypoint python visibench:judge -m submission_tools.replay
```

The demo creates a fresh verified ZIP in the named volume and prints its run directory. The replay command checks previously recorded predictions against their original tasks. Both run without a GPU or API credentials. [Export and validation commands](submission/validation_evidence/docker-verification.md)

## Full CPU or GPU application

With Docker Desktop running Linux containers, run **one** command in PowerShell from the repository root and open [localhost:8080](http://localhost:8080).

```powershell
.\deploy\start-full.ps1 cpu
# Or, for GPU inference and training:
.\deploy\start-full.ps1 gpu
```

For live SmolVLM, mount the pinned checkpoint under `.model-cache/753c1752602b5e739af7a7fa6947a635051897a3/`. LoRA inference also requires the matching adapter weights. Ollama uses the host installation. Optional Gemini and Groq credentials belong in the backend's local `.env`. Playground requires explicit free-plan confirmation. [Runtime verification](submission/validation_evidence/full-app/report.md) · [Native setup and CLI](docs/operations.md)

## Validation and reproducibility

The release suite recorded **159 native passes and two optional skips**. The separate CUDA suite passed all four tests. The production frontend built successfully. **All eight implementation mutations were detected.** Three network-isolated Docker runs each generated eight images and 24 verified questions. Two runs with the same seed reproduced the dataset fingerprint, and changing the seed changed it. [Release evidence](submission/validation_evidence/release-v1/) · [Validation methodology](submission/documentation/validation.md)

## Technology stack

Python, NumPy, Matplotlib and Pillow generate the visuals. FastAPI serves the React, TypeScript and Vite application. PyTorch, Transformers and PEFT support local inference and adaptation. The CPU judge runs independently of the optional ML stack.

## Limitations and future scope

Synthetic documents cover a controlled range of layouts. Performance on real financial statements, scanned reports and enterprise dashboards needs independent measurement. Small held-out panels limit the conclusions that can be drawn about training. Provider revisions, partial coverage and strict answer parsing also affect comparisons.

## Repository and submission resources

| Location | Contents |
|---|---|
| [dataset_factory](dataset_factory/) · [configs](configs/) | Rendering, task generation, verification and versioned presets |
| [visibench](visibench/) · [adaptation](adaptation/) | Inference, scoring, capability analysis and training studies |
| [api](api/) · [frontend](frontend/) · [deploy](deploy/) | Backend, production interface and runtime profiles |
| [submission](submission/) | Judge artifacts, original matched predictions, technical documentation and validation evidence |

The two-member team developed VisiBench for Innodata AI Hackathon Track 2. [Submission checklist](submission/RELEASE.md) · [Walkthrough](submission/demo/walkthrough.webm) · [Tools, models and attribution](submission/documentation/technical.md)
