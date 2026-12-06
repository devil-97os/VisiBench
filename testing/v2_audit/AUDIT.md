# VisiBench V2 development audit

100 new diagnostic images, 25 per type, across 17 domains and nine style families. All were rendered at 1024 × 768. Visual complexities were 43 easy, 23 medium and 34 hard. The question selector used 99 images for 300 questions. The image manifest contains all 100. The hardest tasks remain available through the original V1 generator.

| Measurement | V1 development audit | V2 development audit |
|---|---:|---:|
| Images / independently verified questions | 200 / 500 | 100 / 300 |
| Easy / medium / hard questions | 136 / 234 / 130 | 105 / 135 / 60 |
| Easy / medium / hard share | 27.2% / 46.8% / 26.0% | 35% / 45% / 20% |
| Question generation seconds | 40.81 | 39.24 |
| Questions per second | 12.25 | 7.65 |
| Image generation and validation throughput | 4.48 images/s | 3.78 images/s |
| Peak working set through image generation | 151.8 MiB | 188.6 MiB |

V1 used seven different resolutions. V2 used one higher-resolution preset and inspected rendered text before accepting an image. These timings describe the actual audits rather than a controlled speed comparison. The first V2 generator run reported 31.06 s before its preview. A fresh replay took 26.45 s including preview and image validation; whole-pipeline peak working set was 196.4 MiB. All image metadata and hashes, canonical questions, and public inference exports matched on replay. [Replay measurements](replay.json)

## Layout and readability

I inspected the V1 768 × 512 sheet and the V2 audit contact sheet. The V1 examples have centered titles, boxed axes and centered table numbers. On V2, title, domain, unit and synthetic-data subtitle have distinct positions, quantitative grid lines follow the value axis, and table values line up along their right edge. Publication and academic styles use serif headings while corporate, presentation and dashboard styles use sans serif. Plot-relative annotation collision detection remains active. Direct labels can still disappear on crowded multi-series plots. Those series supply comparisons only when the renderer confirms sufficient separation. Some three-row tables have generous vertical spacing. Thumbnail review supplements the per-image text bounding-box checks. [V2 contact sheet](dataset/preview.png) · [Question previews](questions_preview.png)

## Calibration

The standard distribution contains 58 arithmetic, 58 comparison, 57 ratio/percentage, 56 extraction, 43 multi-step and 28 trend questions. Visual complexity does not select the question tier. Presets can target 60/35/5, 35/45/20 or 20/40/40; explicit distribution weights override the preset. The balanced audit had zero deviation in all tiers. 3,448 candidate instances failed eligibility checks, including 568 involving hidden exact values.

V2 favors whole-number inputs and caps selected arithmetic operands. Two-row total comparisons require two series. Paired-contribution tasks read two visible numbers and explicitly ask for the second as a share of their combined total, rounded to a whole percent. The independent verifier checks this with rational arithmetic and integer remainder rounding. Geometry-only comparisons retain the V1 separation and tie checks. No tasks depend on an inferred exact tick value.

Counts of reasoning operations describe the task design. Reading an annotation costs zero; comparing two quantities costs one; summing each of two pairs then subtracting costs three. Sorting or scanning a series for a maximum counts as a single visual comparison. For the historical V1 corpus, a retrospective estimate counts individual additions for full-column totals and one operation for a rank or a count. Under this rubric 129/500 tasks exceeded three operations (mean 2.64). V2 records 56 zero-operation, 147 one-operation, 37 two-operation and 60 three-operation tasks (mean 1.34). These are design estimates, not observed cognitive effort.

| Tier | Actual question | Verified answer |
|---|---|---|
| Easy | What value is shown for Wood in Site A? Give your answer in kg. | 240 kg |
| Medium | In Coastal, what is the absolute difference between Fri and Sat? Give your answer in mm. | 5 mm |
| Hard | Use the printed percentages. Of Line C and Line I combined in Shift 1, what percentage comes from Line I? Give the nearest whole percent (round halves up). | 66% |

Pretrained SmolVLM scored 3/12 on a seeded panel from the published V2 tasks. It scored 1/4 easy, 2/5 medium and 0/3 hard, with 12 valid responses. The panel covered all six reasoning categories. The tasks differ from V1 and the sample is too small to infer a population difficulty curve. A larger predeclared panel spanning tiers, templates and visual types would be the next calibration measurement. [Predictions](local_calibration/predictions.csv)

## Reproduction in PowerShell

Run from F:\AI. Fresh output directories protect the published audit. For an exact temporary replay of the recorded dataset, run the last command.

```powershell
$p = ".\.venv\Scripts\python.exe"
& $p -m dataset_factory.cli generate --config configs/v2_audit.yaml --output testing/v2_reproduction/dataset
& $p -m dataset_factory.cli questions --input testing/v2_reproduction/dataset --output testing/v2_reproduction/questions --seed 406002 --count 300 --questions-per-image 5 --preset balanced
& $p -m dataset_factory.cli validate-questions --input testing/v2_reproduction/questions
& $p -m testing.qa_preview testing/v2_reproduction/questions testing/v2_reproduction/questions_preview.png
& $p -m testing.v2_replay
```

Use the existing image config keys for style, domain, visual type, complexity and resolution. Use QA filters for question category and difficulty. The read-only FastAPI route `GET /api/dataset/generation-options` exposes the available settings. The frontend remains unchanged.

## Implementation

The CPU suite passed 123 tests in 22.62 seconds. Four GPU integration tests passed in 22.61 seconds. No tests were skipped. Mutation tests changed answer values, units, precision, visible evidence, difficulty, operation counts, image hashes and duplicate identities in isolated fixtures. The verifier rejected the mutations. The post-change V1 verifier replayed all 500 historical questions successfully. The V1 and V2 development image manifests shared no image hash or equivalent numerical-data identity.

Created `configs/v2_audit.yaml`, `dataset_factory/v2_style.py`, `dataset_factory/qa/calibration.py`, `testing/v2_replay.py` and `tests/test_v2.py`. Updated the existing generation config, pipeline, rendering finish step, question CLI, QA dataset generator, visibility checks, preview tool and FastAPI options endpoint. V1 rendering and question policies remain the defaults. Raw image metadata, seeds and SHA-256 hashes are in [the image manifest](dataset/manifest.jsonl); every bound task retains its template, parameters, verified answer and fingerprint in [the question manifest](questions/questions.jsonl).

