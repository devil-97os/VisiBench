# Track 2 submission crosswalk

This is the team's internal crosswalk against the five deliverables supplied by Hack2skill Support. The organizer's full validation matrix, video duration and upload format are awaiting organizer clarification. Track 2 accepts the two-member team and does not require Harbor or a Track 1 starter repository.

| Confirmed deliverable | Implementation and evidence | Reproduction | Status and limitation |
|---|---|---|---|
| Runnable source | Dockerfile, requirements-core.lock, dataset_factory, submission_tools/demo.py, reproducibility/linux-v1/checks.json | Build the image, run demo with network none | Verified and complete for the CPU core. GPU, API and web development environments are separate. |
| Generated tasks and model findings | Fresh versioned package with pixels, metadata, QA, CSV, JSONL, ZIP and fingerprint. model_evaluation contains original matched diagnostic tasks and historical predictions. | demo --preset repro and python -m submission_tools.findings NEW_DIRECTORY | Verified and complete for the sampled synthetic family. Groq's incomplete run has its own denominator. |
| Validation evidence, metrics, failures and manual fixes | validation_evidence, mutation_evidence, reproducibility; tests and renderer replay | python -m pytest tests -q and python -m submission_tools.mutations NEW_DIRECTORY | Implemented but not fully verified. Team human review and organizer-specific matrix sign-off remain open. |
| Technical explanation | technical.md, validation.md, repository README and recorded findings | Follow the quickstart and compare the resulting summary and fingerprint | Verified and complete for the documented implementation. |
| Walkthrough video | demo/walkthrough.md and machine-recorded walkthrough where available | Follow the two-speaker run sheet | Final team narration, format approval and upload remain outstanding. |

Judges will execute submissions in a standardized Docker environment. Whether they require live inference inside that environment is awaiting organizer clarification. The offline core and historical results are explicitly labelled. The December 20 finalist presentation is distinct from uploading the submission video.

