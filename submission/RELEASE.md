# Track 2 release checklist

| Deliverable | Inspect |
|---|---|
| Runnable source | Root Dockerfile, dataset_factory, visibench, api, frontend, deploy and submission_tools. Follow the [judge quickstart](../README.md). |
| Tasks and findings | [Question-on-image package](sample_tasks_question_images/demo-2c88fe7b6ecb/summary.md), sibling tasks.zip, qa/questions.jsonl and visuals; [recorded model findings](model_evaluation/findings.md). |
| Validation evidence | [Docker checks](validation_evidence/docker-verification.md), [production checks](validation_evidence/full-app/report.md), [human review](validation_evidence/readability.md), mutation_evidence and reproducibility. |
| Technical explanation | [Architecture, design and attribution](documentation/technical.md), [verification methods](documentation/validation.md) and [internal compliance matrix](documentation/compliance.md). |
| Walkthrough | [Recorded walkthrough](demo/walkthrough.webm) and [two-speaker script](demo/walkthrough.md). Team review, final narration and official portal upload are pending. |

The team has two members. Public names and roles have not been confirmed. Check organizer instructions for final video format, repository access and submission files. Provide judge access to the private repository. The project source excludes credentials, installed runtimes and heavyweight model weights. Optional live models require locally provisioned weights and adapters. The offline judge is self-contained after build.

## Release verification commands

Run the native core suite with the project interpreter and the optional ML tests with the configured CUDA environment. The production profile and platform-specific setup are documented in the root README.

```powershell
.venv/Scripts/python -m pytest -q
.venv-ml/Scripts/python -m pytest -q visibench/adapt/test_smoke.py visibench/evaluation/test_gpu.py
npm --prefix frontend run build
docker run --rm --network none --entrypoint python visibench:judge -m submission_tools.mutations /tmp/mutations
```
