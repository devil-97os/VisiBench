# Controlled SmolVLM pilot

Frozen protocol SHA-256 `5cbb278d52335f89a54041c90c7d0402ff90110fc8161182aa00c894500a84fa`.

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
| general | 20 | 5 | 5.159, 0.954, 3.434, 2.479, 2.780 | 4.506 | 31.84 s | 1.23 / 1.90 GiB |
| targeted | 20 | 5 | 1.328, 1.353, 2.214, 4.309, 1.221 | 4.535 | 21.33 s | 1.23 / 1.68 GiB |

Each arm trained 819,200 of 508,301,504 parameters. Both frozen-weight checks passed. Each saved adapter was reloaded for held-out inference.

## Frozen held-out results

| Model | Correct | Accuracy | Median latency |
|---|---:|---:|---:|
| base | 6/16 | 37.5% | 0.413 s |
| general | 6/16 | 37.5% | 0.475 s |
| targeted | 6/16 | 37.5% | 0.500 s |

base to general gained 0 and lost 0 correct answers (+0.00 percentage points, exact paired p = 1.000).

base to targeted gained 0 and lost 0 correct answers (+0.00 percentage points, exact paired p = 1.000).

general to targeted gained 0 and lost 0 correct answers (+0.00 percentage points, exact paired p = 1.000).

## Scope

Across arms, 1 image pair(s) met the near-duplicate screening criteria. 0 matched the similarity threshold. Exact image and structured-value checks also covered both prior development sets and the smoke-training splits.

Validation loss was recorded on eight examples with fixed settings. One optimizer seed and one epoch per final arm constrain inference. Training and held-out tasks use the same synthetic template family. Results reflect the entire curriculum, including its difficulty mix.

The frozen protocol contains the full dataset composition. Per-question predictions, task hashes, generation settings, paired breakdowns and adapter checksums are in the comparison and runs directories.
