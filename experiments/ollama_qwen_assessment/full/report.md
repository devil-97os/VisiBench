# Diagnostic evaluation

qwen3-vl:4b-instruct-q4_K_M, revision `84f7ed8042fa7cdbd902f7dcb7d0370e032095047cc3244179f263b77b5bc318`.

57 correct out of 100 scheduled (57.0%).
Incorrect parsed answers 40. Invalid responses 2. Failed requests 1.

| Question category | Samples | Correct | Overall accuracy | Support < 10 |
| --- | ---: | ---: | ---: | --- |
| arithmetic | 16 | 6 | 37.5% | False |
| comparison | 20 | 19 | 95.0% | False |
| extraction | 17 | 17 | 100.0% | False |
| multi_step | 16 | 1 | 6.2% | False |
| ratios_percentages | 16 | 8 | 50.0% | False |
| trend | 15 | 6 | 40.0% | False |

All seven breakdowns and visual type by question category are in breakdowns.json.
Latency statistics in metrics.json are in seconds. P95 uses nearest rank.

Valid responses 97.0%. Request failures 1.0%.
Accuracy among parsed responses 57/97.
Total inference time 111.534 seconds across 100 timed requests.
Mean 1.115 s, median 0.785 s, P95 1.206 s.
