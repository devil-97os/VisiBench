# Phase 2 engineering report

The development export contains **500 independently verified questions from 197 of the 200 diagnostic images**. All 27 templates occurred in this run. Three unannotated stacks had no visually decisive maximum. Their audit IDs are bar_000006, bar_000086, and bar_000090. The held-out benchmark directory remained empty.

[Canonical JSONL](questions/questions.jsonl) · [Inspection CSV](questions/inspection.csv) · [Image and question inputs](questions/inference.jsonl) · [Supervised conversations](questions/conversations.jsonl) · [Generation and distribution report](questions/report.json) · [Candidate rejections](questions/rejections.jsonl) · [Reviewed examples](qa_preview.png)

## Coverage

| Question category | Accepted |
| --- | ---: |
| Extraction | 73 |
| Comparison | 116 |
| Arithmetic | 75 |
| Ratios and percentages | 75 |
| Trend | 87 |
| Multi-step | 74 |

Easy questions account for 136 records, medium for 234, and hard for 130. The source mix is 108 bars, 134 lines, 108 pies, and 150 tables. All 13 active visual subtype labels, 3 visual complexities and 17 semantic domains appear. The demo uses up to three questions per image and a total cap of 500. Selection favors distinct operations and coverage of source images within the available evidence.

## Compatibility and evidence

| Source structure | Available operations | Evidence requirement |
| --- | --- | --- |
| Vertical, horizontal, grouped bar | Extraction, category or series comparisons, arithmetic, ratios, cross-series sums | Exact operations read visible bar labels. Geometric comparisons use the rendered value axis and at least a 12-pixel difference. |
| Stacked bar | Highest complete stack | Compare positive-stack endpoints on the same scale. The current renderer does not print segment values or totals. |
| Single and multiple lines (trend, seasonal, categorical) | Category comparisons, lookup, arithmetic, ratios, ordered intervals, decline count, direction; series comparisons and net change where applicable | Read exact annotations or use point positions. For a largest interval or net change, the difference between the two best geometric changes must exceed 24 pixels. Percentage change requires chronological labels and a positive printed baseline. |
| Standard and exploded pie | Displayed percentage, label comparison, largest or smallest category, percentage-point gap | Use printed percentages in the legend or slices. Without percentages, compare wedge spans only if the relevant separation exceeds 16 degrees. The same geometry code accepts a replayable doughnut; this corpus exercises solid pies only. |
| Numerical, mixed, financial, inventory table | Printed cell lookup, extrema, boolean or pairwise comparison, count above reference, aggregate, mean, difference, ratio, row sum comparison, row-total difference, two-group arithmetic | Match row and column headers and read Matplotlib cell strings. Cross-column operations require multiple numeric series and a common visible unit. The four tags share one renderer. |

The registry defines the following operation IDs. Exported IDs append `_v1`.

- Extraction: `lookup`, `percent`.
- Comparison: `higher`, `highest`, `lowest`, `above`, `greater`, `stack`, `series_high`.
- Arithmetic: `sum`, `difference`, `total`, `mean`, `row_gap`.
- Ratios and percentages: `ratio`, `change`, `share`, `pie_gap`.
- Trend: `interval`, `drop`, `falls`, `direction`.
- Multi-step: `joint`, `row_max`, `groups`, `net`, `top_share`.

Each template has two wording variants. The template ID dispatches parameter enumeration, compatibility, evidence rules, primary calculation, and reference verification. It requires source identity, replay metadata, visible category and series labels, and the operation-specific evidence above. For trend classification, all adjacent differences must be positive for strictly increasing, negative for strictly decreasing, or zero for constant. All other patterns are mixed. For unlabeled points, any visually unresolved adjacent step excludes that classification.

## Ground truth and separation of inputs

The image observer inspects the fully laid-out Matplotlib figure. The QA engine compares the original file hash and the replay hash, checks text bounds and table containment, and reads rendered labels and coordinates. This avoids treating raw values or the requested annotation style as proof that an exact number is readable.

Ground truth uses decimal arithmetic on printed values. A separate reference module computes answers with rational arithmetic, including independent rounding. The JSON schema distinguishes integers, decimal strings, categorical labels, booleans, multiple-choice labels, and ordered lists. Decimal strings preserve precision when loading JSON in other languages. The export stores canonical and display answers, units, and an absolute tolerance of zero for numeric responses. Rounded questions explicitly request two decimal places with exact halves rounded away from zero.

Only the image reference and question are present in inference JSONL. CSV and canonical JSONL contain answers for inspection. The optional conversation export places the answer in the assistant message and leaves image processing and token conventions to a future adapter. Source PNGs are referenced in place.

## Rejections and integrity

The run logged **11,237 rejected candidate instances**. These counts include multiple attempted bindings for the same template and image. No accepted record failed validation.

| Rejection reason | Attempts |
| --- | ---: |
| Exact values hidden | 9,902 |
| Chronological axis required | 602 |
| Multiple series required | 223 |
| Multiple exact series required | 187 |
| Tied or visually close extrema | 109 |
| Tied or visually close pair | 74 |
| Unclear threshold crossing | 74 |
| Unclear adjacent steps | 34 |
| No clear net increase | 18 |
| Tied or visually close series | 13 |
| No clear interval in requested direction | 1 |

The QA seed is separate from the image-generation seeds. All questions inherit the source split. Instance fingerprints bind the template and selected parameters to canonical source data. Manifest checks and a persistent, locked split registry use image hashes, labeled-data fingerprints and numeric-series fingerprints to detect reuse across splits. The registry records only identities and split assignments. Keep a common registry for all producers that must share a split boundary.

## Visual review

I inspected six actual image–question–answer examples covering every category and visual type. In the training-distance chart, Week 4 has the tallest complete stack. The Friday page-view slice explicitly reads 10%. The electricity table gives 394 and 484 kWh for Building A in June and October, a difference of 90 kWh. January and June read 12% and 15% on the electricity pie, a gap of 3 percentage points. The Catalog line's largest upward step runs from Wed to Thu. In the support-ticket table, Nov has the highest row sum, 400 + 357 = 757. The remaining records received automated replay and independent calculation checks.

## Verification, measured performance and limits

Generation of the final export took **40.81 seconds**, or **12.25 accepted questions per second**, including source inspection, candidate selection, reference verification and export preparation. The separate validation command replayed the source images and checked the exported records again. The full suite passed **61 tests**, including the 17 existing image-engine tests. In a second diagnostic run with equal visual-type weights, the engine generated and revalidated exactly **25 bar, 25 line, 25 pie and 25 table questions** across 100 images. That run also exercised image and output folders on different Windows drives.

Automated coverage includes hand-calculated negative and decimal values, half ties, zero denominators, nonpositive change baselines, tied extrema, hidden values, displayed rounding, mixed-unit rejection, deterministic exports, tampering, split conflicts, benchmark overwrite protection, shortfalls, and exports across Windows drives. The six answer types all occurred in the development export. Per-image data and question counts, target deviations, and rejection reasons are available in the machine-readable report.

The replay gate supports generator version 0.1.2 in an environment that reproduces the source raster. Unsupported older versions or different font and rendering environments can leave an input with no eligible questions. Pixel and angle thresholds are conservative heuristics; the manual review covers the six examples above. The system omits approximate numeric answers and products of columns without known compatible semantics. Weighted selection uses bounded candidate enumeration and greedy assignment, so a requested joint distribution can be infeasible or missed. The demo ran on Windows with PNGs. Cross-platform reproducibility and maximum throughput on large production corpora remain unmeasured.

## Implementation and commands

New modules are `dataset_factory/qa/__init__.py`, `templates.py`, `visibility.py`, `answers.py`, `reference.py`, `dataset.py`, and `registry.py`. The existing CLI and renderer gained QA subcommands and a context-local read-only figure observer. Other changes are the README, `tests/test_questions.py`, and `testing/qa_preview.py`. The generated QA dataset, preview, report, and split registry are stored separately from the source images.

From the VisiBench root with the project environment active:

```text
python -m dataset_factory.cli questions --input testing/dataset --output testing/questions --seed 42 --questions-per-image 3 --count 500 --conversational
python -m dataset_factory.cli validate-questions --input testing/questions
python -m testing.qa_preview testing/questions testing/qa_preview.png
python -m pytest -q
```

The demo already exists. Choose a fresh output path for another run or add `--overwrite` to replace this development export. The [README](../README.md) includes filter and distribution examples.
