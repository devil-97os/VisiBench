# Experimental Qwen3-VL assessment

Qwen answered 57/100 correctly. SmolVLM answered 31/100 on the identical ordered panel. Scorer 1.0.2.

The 12 balanced diagnostic checks scored 10/12. Each transport trace matched the source image SHA-256 and neutral prompt. Red and blue image controls used an identical question. See [control responses](controls.json) and [all sanity responses with paths](sanity_final/inspection.csv).

Ollama 0.40.19 served Q4_K_M revision `84f7ed8042fa7cdbd902f7dcb7d0370e032095047cc3244179f263b77b5bc318` on llamacpp with a 4096-token context. Temperature 0, seed 42, batch size 1, 24 output tokens. The client sent original image bytes as base64, without resizing. The server advertises a qwen3vl_merger projector, 16-pixel patches and spatial merge size 2. Exact intermediate pixel grids were not returned.

| Metric | SmolVLM base | Qwen3-VL |
|---|---:|---:|
| overall_accuracy | 0.310 | 0.570 |
| validity_rate | 0.960 | 0.970 |
| invalid_response_rate | 0.040 | 0.020 |
| failure_rate | 0.000 | 0.010 |
| latency_mean | 0.598 | 1.115 |
| latency_median | 0.450 | 0.785 |
| latency_p95 | 0.625 | 1.206 |
| inference_seconds | 59.836 | 111.534 |

Rates are fractions and latency is in seconds. Full evaluation wall time from experiment start through scoring was 113.10 s. Ollama reported 406 generated tokens at 89.45 tokens/s during decoding.

Ollama reported 3,571,890,257 bytes resident in VRAM, equal to its total model allocation. SmolVLM's earlier GPU smoke run measured 970.49 MiB allocated after load using PyTorch. These are different memory counters; a comparable 100-panel high-water mark is unavailable.

| Group | Samples | SmolVLM correct | Qwen correct |
|---|---:|---:|---:|
| bar | 25 | 11 | 15 |
| line | 25 | 4 | 8 |
| pie | 25 | 12 | 25 |
| table | 25 | 4 | 9 |
| arithmetic | 16 | 0 | 6 |
| comparison | 20 | 14 | 19 |
| extraction | 17 | 13 | 17 |
| multi_step | 16 | 0 | 1 |
| ratios_percentages | 16 | 0 | 8 |
| trend | 15 | 4 | 6 |
| easy | 35 | 25 | 34 |
| hard | 29 | 0 | 2 |
| medium | 36 | 6 | 21 |

[Individual errors and original images](failure_analysis.md) · [All paired responses](paired/per_sample_comparison.csv) · [Raw transport telemetry](full_transport.jsonl)

**Recommendation: RETAIN as an additional experimental local benchmark model.** Qwen gained 26 percentage points on this panel, including 25/25 pies and 17/17 extraction questions. Its median latency rose by 0.335 seconds. It scored 2/29 on hard questions and 1/16 on multi-step questions.

One request failed with a server-side CUDA out-of-memory error after 12.78 seconds. It remains in the denominator. All 99 completed response traces independently matched the scheduled image and prompt. The telemetry wrapper logged only successful replies, so there is no returned token timing or image hash trace for the failed call. Ollama logged actual image decoding. A device-wide snapshot during the panel showed 4,722/8,151 MiB used and 94% GPU utilization.

The initial selector produced an unbalanced pilot. The final sanity set retained the first three eligible images per type and added two line images outside the full panel, reusing ten verified responses. Neither the neutral prompt nor the scorer was adjusted. These diagnostic results do not establish held-out accuracy or isolate the effect of quantization.
