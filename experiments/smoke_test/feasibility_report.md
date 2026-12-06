# PASS — genuine GPU LoRA training and adapter reload succeeded

HuggingFaceTB/SmolVLM-500M-Instruct (Apache-2.0), revision `753c1752602b5e739af7a7fa6947a635051897a3`. NVIDIA GeForce RTX 5060 Laptop GPU, CUDA 12.8, PyTorch 2.9.1+cu128, torch.bfloat16.

## Optimization

32 independent training and 8 validation examples. 12 AdamW updates with four microbatches per update. Training took 50.09 seconds including per-microbatch tokenization, masking checks, and logging.
Trainable parameters: 819,200 of 508,301,504 (0.1612%). Rank 8, alpha 16, dropout 0.05. Only the language self-attention query and value projections received adapters.

Per-update mean losses: 6.13078, 7.20203, 6.68724, 0.04820, 5.12666, 0.08001, 0.09766, 0.20688, 0.00156, 5.05007, 6.41898, 0.06136.
Validation loss (mean of eight answer-token means): 6.68378.

Across 48 verified training microbatches, total sequence length ranged from 360 to 369. Full input shapes and decoded supervised spans are in mask_checks.jsonl.

Every update had a finite, nonzero gradient norm. Hashes of all frozen base parameters matched before and after optimization. The trainable digest changed. Saved safetensors matched the trained tensors and the cleanly reloaded PEFT tensors exactly.
Adapter weights: 3,294,888 bytes.

## GPU memory

| Measurement | MiB |
| --- | ---: |
| Allocated before load | 0.00 |
| Allocated after load | 970.49 |
| Training forward peak allocated | 1219.23 |
| Training backward peak allocated | 1251.72 |
| Training peak reserved | 1508.00 |
| Allocated after cleanup | 17.25 |

These peaks are PyTorch allocator statistics. Device-wide free memory is also recorded. Per-prediction latency and allocated/reserved peaks are in the inference JSONL files.

## Inference panel

Twelve diagnostic images were reused before and after training, three per visual type. Both passes used the same official template, processor settings, greedy decoding, and 24-token continuation limit. The table shows decoded text. The JSONL files also retain token IDs and whitespace.

| Sample | Expected | Baseline | With adapter |
| --- | --- | --- | --- |
| diagnostic_bar_000200_q01 | true |  Yes. |  Yes. |
| diagnostic_bar_000181_q01 | 3190 |  2480. |  2480. |
| diagnostic_bar_000111_q01 | 34.29 |  347. |  347. |
| diagnostic_line_000177_q01 | 81 |  85. |  85. |
| diagnostic_line_000113_q01 | Rehab |  Orthopedics. |  Orthopedics. |
| diagnostic_line_000035_q01 | 36.67 |  60. |  66. |
| diagnostic_pie_000020_q01 | 10 |  10%. |  10. |
| diagnostic_pie_000027_q01 | 3 |  1%. |  1%. |
| diagnostic_pie_000070_q01 | Line I |  Line A. |  Line A. |
| diagnostic_table_000069_q01 | 352 |  352. |  352. |
| diagnostic_table_000068_q01 | 353 |  39. |  39. |
| diagnostic_table_000121_q01 | 32.33 |  0.04. |  0.04. |

This single Windows GPU smoke test establishes feasibility. The small diagnostic panel and validation loss do not establish generalization or a benchmark accuracy improvement. The held-out benchmark was not used for training or evaluation.

See [executable commands and protocol](../../visibench/LOCAL_TRAINING.md).

## Verification at handoff

The repository suite passed 67 tests in 14.71 seconds. The separate ML suite passed three tests in 32.37 seconds, including the real CUDA processor and supervision check. Across both suites, 70 tests passed and zero were skipped.

The saved PEFT configuration lists 64 language query and value projections. The SHA-256 of `adapter/adapter_model.safetensors` is `7467c13d404dcf87c010e7e36e0a693258a9cc4f4166d9b9a33675aac5325add`. Inspection of the completed artifacts confirmed 12 consecutive optimizer updates, 48 finite microbatch losses, and 12 paired successful predictions. Two raw responses changed.
