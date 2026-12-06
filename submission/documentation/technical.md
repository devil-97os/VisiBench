# VisiBench technical explanation

A table lookup, a percentage-point difference and an arithmetic sum can look plausible even when wrong. VisiBench makes the source numbers, displayed values and correctness decisions inspectable. Its application is the reliability of numerical visual reading in financial, educational, scientific and public-sector reports. Synthetic subjects and values are fictional.

```mermaid
flowchart LR
  A[Seed and split] --> B[Structured data and renderer]
  B --> C[Image and visible evidence]
  C --> D[Eligible question template]
  D --> E[Independent answer checks]
  E --> F[Image and question only]
  F --> G[Model adapter]
  G --> H[Frozen scorer and diagnostic analysis]
  H --> I[Independent training curriculum]
  I --> J[LoRA training and paired held-out test]
```

## Tasks and validation

Separate seed streams control domain, data, appearance and layout. NumPy generates values and Matplotlib Agg renders the data on CPU. Pillow manages image formats and previews. Bar orientation and stacking, line patterns, percentage labels and table cells are preserved in metadata. Layout, annotation suppression and legend placement depend on available space. The earlier 200-image audit exercised 17 domains, nine style families and seven resolutions. The 100-image V2 development audit recorded 300 verified questions. The judge preset uses a fixed 768 × 512 canvas for repeatability.

V1 provides the original question library. V2 restricts operands, reasoning depth and required precision, and targets distributions of question difficulty independently of image complexity. Printed pie shares can differ from exact raw fractions. Questions about printed shares use those visible labels. Exact numerical chart tasks require readable printed values. Renderer replay checks what was actually drawn. An independent reference implementation uses rational arithmetic or logical invariants. The resulting task includes question, answer, units, rounding and template parameters. The model-facing export contains only image and question. Rejections and any count shortfall remain in the report.

## Evaluation and findings

SmolVLM-500M was a feasible baseline for the available laptop and genuine LoRA training. Ollama's quantized Qwen3-VL offered a larger local comparator. Gemini Flash Lite and the Groq-hosted Qwen provided provider-hosted comparisons under confirmed free accounts. No external inference was required for the submission package. The optional CPU example uses locally mounted SmolVLM weights.

Scorer 1.0.2 parses without consulting the expected answer, then applies the declared answer type, unit and tolerance. Empty, ambiguous, unparseable and failed responses are visible outcomes. Full diagnostic accuracy uses all 100 scheduled tasks. Partial Groq coverage is reported separately. The common-subset file scores only shared IDs. Provider latencies include different service and runtime conditions. Original tasks and image hashes accompany the historical responses. Synthetic-to-real transfer, quantization, model capacity, changes to provider versions, strict parsing and small subgroups constrain interpretation. The recorded Qwen response “mixed (all other patterns)” remains subject to the original parser.

## Adaptation research

Diagnostic results prioritize well-supported weaknesses. General and targeted arms use separate training data, shared validation and a frozen held-out panel. Only language-attention query/value LoRA parameters train, using assistant-token labels. Recomputed base hashes and saved-versus-memory adapter tensors test parameter integrity. Models reload for real inference. Phase 4's matched five-update arms produced zero correctness transitions on both 16-image panels. The small panels and one optimizer seed cannot establish equivalence.

Phase 5 prepared 100 general and 100 targeted training tasks, 40 validation tasks and a separate frozen 200-task panel. The development probes ran on 12 images with paired extraction, arithmetic and text-only controls. See phase5_development.json. The submission audit found no completed scaled optimizer journals or final held-out predictions. The Phase 5 training protocol is experimental. These development observations cannot identify a model's internal reasoning.

## Tools, attribution and licenses

OpenAI Codex assisted with engineering, test execution, documentation and AI-based visual inspection. The team supplied the human preview review and separately reported an additional AI-assisted answer check; the identity of that second tool was not supplied. No generative image model supplied chart pixels or reference answers.

The model authors and library maintainers own their respective work. HuggingFaceTB's pinned SmolVLM-500M-Instruct and the upstream Qwen3-VL-4B-Instruct model cards declare Apache-2.0. The Ollama tag is a Q4_K_M deployment. Gemini and Groq-hosted models were accessed as services; their responses are included solely as historical evaluation evidence. Model weights and API keys are excluded. [SmolVLM card](https://huggingface.co/HuggingFaceTB/SmolVLM-500M-Instruct) · [Qwen model card](https://huggingface.co/Qwen/Qwen3-VL-4B-Instruct)

The core uses Python, NumPy, Matplotlib, Pillow and PyYAML; installed package metadata and wheel license notices are retained in the image. Matplotlib ships its own license and font notices; NumPy includes BSD-family and bundled-component notices, Pillow uses MIT-CMU and PyYAML uses MIT. Development uses pytest (MIT), FastAPI (MIT), Uvicorn (BSD-3-Clause), Pydantic (MIT), React, TypeScript, Vite, Tailwind, Lucide and Recharts. Optional ML uses PyTorch, Transformers, PEFT, Safetensors and the Ollama llama.cpp runner. Dependency licenses and versions in the installed runtimes are recorded under documentation. The team must decide the license for its own source before public distribution.

