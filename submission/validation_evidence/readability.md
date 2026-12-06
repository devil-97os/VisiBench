# Readability review and response

## Team member's human review

A team member confirmed reviewing the original eight-task preview in sample_tasks/task_preview.png. They described the titles, numerical labels, legends and layouts as generally clear, and reported no obvious clipping, overlap or major readability defects. This confirmation applies to the displayed preview. The team member explicitly reserved full-resolution originals and tables for separate inspection.

## AI-assisted reviews

The team member separately reported an AI-assisted check of all eight displayed questions and their verified answers. That check found eight correct answers. Its improvement suggestions concerned rounding notes, series contrast, wording, table representation and label sizing. The eight-answer result is AI-assisted evidence.

Codex visually inspected the original seeded contact sheet. Its random eight-image draw contained three bars, three lines and two pies. The two agriculture series used similar ink, though their dash patterns differed. Small typography was more difficult to read in thumbnails than at native resolution.

## Changes and regenerated evidence

The judge preset opts into presentation revision `submission-1` in each image's style metadata. The opt-in preserves historical V2 rendering and QA wording. This revision increases the base axis/legend font setting from 12 to 13 points, assigns distinct blue and burnt-orange inks to the first two lines, keeps dash patterns, and adds a rounding note when printed pie percentages do not total 100. Three wording templates were revised for percentage-point gaps, adjacent decreases and differences between sums. Category names, units and the independent arithmetic verifier still supply the answer.

The preview builder now shuffles with a recorded seed, then includes up to two distinct images per visual type. The team-reviewed original package is retained in sample_tasks/. sample_tasks_v2/ contains a newly generated package. No images or QA records were hand-edited. Use the package fingerprint with the sample ID when distinguishing presentation revisions.

## Codex inspection of the revised output

Codex inspected the revised eight-task preview and opened three full-size 768 × 512 originals. These observations are separate from human review.

| Original | Observation |
|---|---|
| line_000037, Seasonal Harvest Output | Farm A is a solid blue line and Farm B a dashed burnt-orange line. Both legend entries and all ten category labels were visible. At Peas, Farm A is higher. |
| pie_000017, Quarterly Recycling Totals | The seven printed shares total 102%. The rounding note was visible in the subtitle. Textiles at 5% and Electronics at 23% differ by 18 percentage points. |
| table_000021, Weekly Rainfall Totals | Coastal and Inland column headings and all seven rows were distinct. The Coastal entries for Thursday and Saturday are both 60 mm, giving 1.00 for the displayed division. |

The revised preview includes two tables. Codex could read both numerical columns; the other previewed table gives 295 + 780 = 1,075 items. Native-size inspection remains preferable for dense text. A person should separately inspect these originals before the team records final full-resolution human sign-off.

