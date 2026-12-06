# Controlled SmolVLM pilot

Frozen protocol SHA-256 `c7e737a2d18c47fd408bc6fabe328f7a5fe7a27c3a19f6f052afe0b67f73e9ec`.

## Diagnostic evidence

| Reasoning category | Correct | Wilson 95% interval |
|---|---:|---:|
| arithmetic | 0/16 | 0.0%–19.4% |
| comparison | 14/20 | 48.1%–85.5% |
| extraction | 13/17 | 52.7%–90.4% |
| multi_step | 0/16 | 0.0%–19.4% |
| ratios_percentages | 0/16 | 0.0%–19.4% |
| trend | 4/15 | 10.9%–52.0% |

## Training and verification

| Arm | Examples | Updates | Step losses | Validation mean loss | Optimizer time | Peak allocated / reserved |
|---|---:|---:|---|---:|---:|---:|
| general | 20 | 5 | 1.158, 1.956, 4.190, 2.593, 2.134 | 2.570 | 15.05 s | 1.23 / 2.10 GiB |
| targeted | 20 | 5 | 1.269, 2.220, 1.386, 3.678, 3.752 | 2.530 | 15.85 s | 1.23 / 2.10 GiB |

Each arm trained 819,200 of 508,301,504 parameters. Both frozen-weight checks passed. Each saved adapter was reloaded for held-out inference.

## Frozen held-out results

| Model | Correct | Accuracy | Median latency |
|---|---:|---:|---:|
| base | 5/16 | 31.2% | 0.410 s |
| general | 5/16 | 31.2% | 0.466 s |
| targeted | 5/16 | 31.2% | 0.535 s |

base to general gained 0 and lost 0 correct answers (+0.00 percentage points, exact paired p = 1.000).

base to targeted gained 0 and lost 0 correct answers (+0.00 percentage points, exact paired p = 1.000).

general to targeted gained 0 and lost 0 correct answers (+0.00 percentage points, exact paired p = 1.000).

## Scope

Across arms, 1 image pair(s) met the near-duplicate screening criteria. 0 matched the similarity threshold. Exact image and structured-value checks also covered both prior development sets and the smoke-training splits.

Learning rate 8e-05 was selected on eight validation images. Candidate rates [0.0001, 8e-05] yielded one-step losses [2.552558427596523, 2.5523201852520288]. Each final arm trained from the original pretrained weights. One optimizer seed and one epoch per final arm constrain inference. Training and held-out tasks use the same synthetic template family. Results reflect the entire curriculum, including its difficulty mix.

The frozen protocol contains the full dataset composition. Per-question predictions, task hashes, generation settings, paired breakdowns and adapter checksums are in the comparison and runs directories.
