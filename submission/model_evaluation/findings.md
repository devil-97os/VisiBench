# Recorded model evaluation

These predictions belong to original_tasks.jsonl. Each sample joins by ID and image SHA-256. All complete models used the same 100 diagnostic questions. Groq's observed subset is shown separately.

| Model | Correct / observed | Scheduled | Valid | Failures | Median latency |
|---|---:|---:|---:|---:|---:|
| SmolVLM base | 31/100 | 100 | 96.0% | 0 | 0.45 s |
| SmolVLM adapted | 31/100 | 100 | 96.0% | 0 | 0.47 s |
| Qwen local | 57/100 | 100 | 97.0% | 1 | 0.78 s |
| Gemini | 67/100 | 100 | 79.0% | 0 | 2.07 s |
| Groq | 34/57 | 100 | 93.0% | 0 | 0.45 s |

findings.json provides each revision, quantization where recorded, accuracy, invalidity and execution failures by group, and sample IDs for success and failure inspection. common_observed_subset.json recomputes all five models on the identical completed intersection. Latencies reflect historical runner and provider conditions.

Phase 4's two independent held-out pilots returned 6/16 and 5/16 respectively for each of base, general and targeted models. Neither pilot changed a correctness decision. Phase 5's development probes are separate and its scaled-training verdict is pending.
