# Two-speaker walkthrough

walkthrough.webm is an actual captioned sequence of browser captures from a local run plus a view of recorded Docker execution checks. It is silent. It is a backup demonstration, available without cloud quotas. The capture log records the live prediction, latency, export status, mobile navigation and disconnected state. The team can replace it with a narrated recording after the organizer specifies duration and format.

| Screen | Speaker | Action and point |
|---|---|---|
| Overview | 1 | Explain the practical risk of a confidently incorrect numerical answer. Identify historical diagnostic counts and partial results. |
| Dataset Factory | 1 | Generate four fresh visuals. Show reported counts, question, image, verified answer and ZIP download. Mention that rejected tasks stay rejected. |
| AI Playground | 1 | Open a task and explicitly run SmolVLM Base. Show the actual raw answer, latency and frozen scoring decision, including an incorrect answer if one occurs. |
| Capability Analysis and Explorer | 2 | Open one measured weakness with its sample count. Inspect a failure on the original image and compare raw responses. |
| Adapt | 2 | Show the targeted mixture, independent splits, real optimization history and paired null results. Identify recorded training separately from live inference. |
| Docker and validation | 2 | Run the two judge quickstart commands from README. Inspect summary.json, use the seeded preview, show a killed verifier mutation and the corrupted-package exit. |
| Closing | Both | Distinguish team human review from AI-assisted checks and identify limits on synthetic-to-real transfer. |

For a short presentation, use the offline smoke preset and the precomputed training records. For an expanded presentation, add an original task lookup, a parser failure and the independent percentage oracle. Keep the image archive, task ZIP, video, findings and mutation results locally available. Avoid live external provider calls during judging. Do not include the .env file or account console in the recording.

To repeat browser capture from the full development workspace, run the API and Vite commands in README, then run `node testing/studio_browser.mjs --submission`. This starts one new local inference request and one generation job. Preserve the submitted recording before regenerating capture evidence.

