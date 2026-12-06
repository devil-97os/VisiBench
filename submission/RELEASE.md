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

## Final release verification

The release began in a workspace with no Git repository. The release author uses the authenticated account's GitHub noreply address. A staged-content scan inspected Git blobs and nested ZIP contents for the two configured keys, common provider-token signatures and private-key headers. It found zero secret matches. A historical log containing an absolute user-profile path was excluded from the release and retained locally. Historical platform and drive references in experiment evidence describe the original environment.

The native core suite passed 159 tests with two optional skips. The separate native ML suite passed four tests. The frontend production build passed. A clean Git checkout built the judge image and replayed the recorded predictions. Three network-isolated runs each produced eight images and 24 verified questions. The two runs with seed 620061 produced identical fingerprints. Seed 620062 produced a different fingerprint. All eight implementation mutants were killed. In the production browser, seven pages opened and a newly generated ZIP contained 633,046 bytes. The GPU base model and both tested adapters made genuine predictions; all three answered the table comparison incorrectly. No cloud inference or additional training was requested.

Inspect the [release verification records](validation_evidence/release-v1/). The sample package has eight original visuals spanning all four types, 24 question images and separate ground-truth records. Previously recorded experiments and local adapter weights remain on the development machine. Only the team can complete official portal submission, confirm judge access and approve the final video. The organizer PowerPoint template was not present in the project tree and was not edited.
