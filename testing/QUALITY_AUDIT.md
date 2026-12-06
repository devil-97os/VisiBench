# VisiBench quality audit

Generator 0.1.2 was audited on Windows using Python 3.13.15, Matplotlib 3.11.2, NumPy 2.5.5, and Pillow 12.3.0. The deliverable is the [200-image dataset](dataset/) and its [dataset-wide JSONL index](dataset/audit_index.jsonl). The seven resolution folders each contain images, individual metadata, a pipeline manifest, and the generation configuration.

## Coverage

| Visual type | Count | Subtypes in the audit corpus |
| --- | ---: | --- |
| Bar | 50 | 7 vertical, 17 horizontal, 20 grouped, 6 stacked |
| Line | 50 | 17 trend, 20 seasonal, 13 categorical |
| Pie | 50 | 33 standard, 17 exploded |
| Table | 50 | 17 numerical, 9 mixed, 11 financial, 13 inventory |

The corpus includes all 17 semantic domains, 9 built-in style families, 7 preset resolutions, and 3 difficulties (61 easy, 74 medium, 65 hard). This is coverage across the corpus. The legacy doughnut path passed a separate renderer test. Random generation continues to produce solid pies.

## Visual review and bugs fixed

I reviewed all four baseline contact sheets and all four corrected sheets, and opened a representative image of each type at native size. The automated screen examined text bounds and table cell containment on every rendered figure. The initial screen flagged 29 baseline images for review. The final screen, which excludes ticks Matplotlib does not draw, flagged zero of 200.

| Finding | Fix |
| --- | --- |
| Long category labels ran together on narrow grouped, stacked, and line charts. Some numbers were crowded or clipped. | Apply tick rotation where needed, reserve space for annotations, and suppress numeric labels when their boxes collide or exceed the plot. |
| Legends covered bars or lines. Single-series charts omitted the identity of the series. Vertical metadata sometimes described grouped bars. | Place legends above the data, label single series, and record the actual bar layout and axis orientation. |
| Pie palettes reused colors, small slices crowded labels, and some percentages had weak contrast. Portrait pies with side legends used too little of the canvas. | Use distinct slice colors, place crowded labels and percentages in a legend, choose contrasting inline text, and place portrait legends below the pie. |
| Some headers and lines were hard to distinguish. Tables lacked measurement units and had large outer margins. | Choose contrasting table header text, strengthen low-contrast lines, add table units, and use more of the available height. |
| Count data could be fractional, generated categories included repetitions such as January 7, and seasonal labels were independent of the actual series pattern. | Use integer counts, realistic category names, consecutive periods on time-based lines, and periodic data for the seasonal subtype. |
| Dataset validation missed changed image contents. Duplicate detection missed equivalent labeled records with different ordering or chart types. Retry metadata retained the original data seed. | Verify image decoding, size, format, hashes, sidecars, and pie percentages. Compare canonicalized labeled data across sibling manifests and record the effective seed on retries. |

The final visual review found no text collisions, title or label clipping, incorrect legend labels, table cell overflow, or distorted pie proportions in the inspected material. Some layouts still repeat across styles. A few annotations remain close to plotted lines, and tall pies can still have open space around the circular plot.

## Numerical accuracy and integrity

- **200/200 artist checks passed.** The audit inspected Matplotlib bar dimensions, stack baselines and totals, line coordinates, pie wedge angles, table values, legend labels, and visible numeric annotations. It also checked line-to-background contrast, inline pie percentage contrast, table text contrast, axis limits, PNG dimensions, sidecar agreement, and SHA-256 hashes.
- **200/200 replays matched the original PNG bytes.** Each replay used the saved metadata in the same environment. A separate test generated two four-image batches with the same master seed and compared their metadata and PNG bytes.
- Different seeds produced distinct images and content in the tested batches. Changing only the derived style seed changed rendering while preserving categories and numerical values. All four splits produced independent data seeds for the same master seed and index.
- Tests forced duplicates across generation runs, including equivalent data across train and validation. The registry rejected and retried the duplicate. A tampered-image test confirmed that the validator reports a hash mismatch.
- Overwrite protection was tested against a populated benchmark fixture in a temporary directory. The project directory `datasets/benchmark` was empty before and after the audit. The audit wrote its corpus under `testing/dataset` using the diagnostic split.

## Generation performance

| Metric | Measured result |
| --- | ---: |
| Total elapsed time | 44.678 s |
| Average per image | 0.223 s |
| Throughput | 4.48 images/s |
| Peak process working set | 159,178,752 bytes (151.8 MiB) |
| Dataset storage before audit artifacts | 9,186,503 bytes (8.76 MiB) |
| Dataset storage including contact sheets and audit artifacts | 12,184,600 bytes (11.62 MiB) |
| Rejected attempts / duplicates | 0 / 0 |
| Automated tests | 17 passed in 13.59 s |

Wall time covers seven sequential generation batches, their batch previews, and manifest validation. The contact sheets and artist replay pass ran afterward. Peak RAM is the operating system's peak resident working set for the Python process through generation. See [raw performance data](dataset/generation_performance.json) and [audit checks](dataset/audit_checks.json).

## Limits of this audit

- The matrix covered PNG at every preset size. It did not exercise JPEG, WebP, custom pixel dimensions, negative-only datasets, every style/domain combination, or Linux font rendering.
- Financial, inventory, mixed, and numerical table tags share one table renderer. The audit verified all four tags and their cells as generated. Font family and layout diversity remain limited.
- Bounding boxes are an approximation of rendered glyph positions. Artist checks inspect renderer objects and metadata. They do not perform OCR or certify arbitrary inputs.
- Registry matching is scoped to manifests found beside the current output. It can detect reordered, identically labeled data across chart types. It does not infer equivalence after arbitrary relabeling or data rescaling.
- Pie labels round each percentage independently, so some shown percentages add to 99% or 101%. Wedge angles use the underlying values. Generator fixes can change earlier seeds' output across versions.
- The current generator is sequential. The existing worker setting does not enable parallel rendering.

## Commands

Run from the VisiBench root and choose a fresh output folder.

```powershell
.\.venv\Scripts\python.exe -m testing.audit testing/repeat_audit
.\.venv\Scripts\python.exe -m pytest -q
```

[Bar contact sheet](dataset/bar_contact_sheet.png) · [Line contact sheet](dataset/line_contact_sheet.png) · [Pie contact sheet](dataset/pie_contact_sheet.png) · [Table contact sheet](dataset/table_contact_sheet.png)
