# Docker verification for Track 2

Tested on 5 December 2026 using Docker Desktop 29.10.1, Linux AMD64 and WSL 2 on Windows. Docker Desktop initially stopped with a missing Linux engine pipe. Starting Desktop restored service. Its running WSL distribution was docker-desktop, with virtual disks under F:/Docker/Data/disk and F:/Docker/Data/main. Initial free space was 5.66 GB on F:. No global Docker cleanup was performed.

## Judge commands

Run at the root of the source tree. Docker must be able to access registries at build time or have the required images, packages and layers cached.

```sh
docker build -t visibench:judge .
docker run --rm --network none -v visibench-output:/app/output visibench:judge demo
docker run --rm --network none --entrypoint python visibench:judge -m submission_tools.replay
docker compose build
docker compose up -d
```

The first run defaults to V2, seed 620061, eight mixed images and up to three questions per image. A judge can repeat it in another empty volume. A different run ID is expected. Use `--preset standard` (also called `repro`) for 40 images. The supported options include `--count` (4–200), `--questions-per-image` (1–6), `--visual-type` (mixed/bar/line/pie/table), `--difficulty-preset` (beginner/balanced/advanced, V2 only), `--generator-version` (0.1.2/2.0), `--seed` and `--output`. Eligibility can limit the number of questions. The report records the shortfall.

To validate and export the last smoke run, substitute its printed directory name in this PowerShell example. The ZIP can be opened on either Windows or Linux. A writable bind mount at /app/output also works. On Linux, provision bind directories for UID 10001 or use a named volume.

```powershell
$run = 'demo-REPLACE-WITH-PRINTED-ID'
docker run --rm --network none -v visibench-output:/app/output visibench:judge validate "/app/output/$run"
$c = docker create -v visibench-output:/app/output visibench:judge
try { docker cp "${c}:/app/output/$run/tasks.zip" . } finally { docker rm $c }
```

The standard run publishes visuals, relative manifests, individual metadata, QA JSONL/CSV, conversations, registry, generation reports, machine and human summaries, a seeded preview and tasks.zip. Runs are generated in a hidden partial directory and published by rename after ZIP completion. The [example ZIP](../reproducibility/judge-final/quickstart.zip) was copied from a named volume. The [standard package](../reproducibility/judge-final/release/sample/summary.json) includes all six reasoning categories.

## Measured offline verification

| Check | Result |
|---|---|
| Core image | 441,409,453 bytes. Python 3.13 slim Bookworm pinned by digest. No Torch. Non-root UID 10001. |
| Production application | API 474,082,598 bytes. Frontend 82,436,733 bytes. Docker sizes include shared layers. Node builds the locked React production bundle. Unprivileged Nginx serves it and proxies /api through a shared Unix socket. Only loopback port 8080 is published. |
| Optional CPU inference | 1,766,284,828 bytes. Torch 2.9.1+cpu, locally mounted weights. |
| Build context | BuildKit reported 4.65 MB core, 252.51 kB frontend and 150.65 kB API in the recorded builds. These are transfer measurements and depend on the builder cache. |
| Smoke | 8 images, 24 verified questions, 8.86 s wall time including container startup, 122,732 KiB peak process RSS. |
| Standard | 40 images (10 of each type), 115 verified questions on 39 images, 5 questions short of capacity, 1 generation rejection. 46.18 s wall time, 147,376 KiB peak process RSS. |
| Replay | Fresh isolated containers with identical seed 620061 reproduced the full visual and QA manifest fingerprint c00dc335a148ecc998bd29996eb6fe298c491e1827449c8f32f4123a40d395af. Seed 620062 produced 7acaac941a034d6eb28a8c5f350b6dd32c8a0bbe1dbdb9d652bf5a222419c8ec and different domain and question distributions. |
| Offline isolation | No network, GPU, keys, mounted weights, host Python or Node. Each manifest binds image hashes and metadata, and QA binds question text, answers and task IDs. Time, memory, job IDs and ZIP member timestamps are outside the fingerprint. Cross-platform byte identity was not tested. |
| Test results | 127 passed, zero failed/skipped in the container core selection. Native full regression suite had 152 passes and two skips for optional Torch/ML tests. |
| Mutations | 8 baseline-green implementation mutations killed, 0 survived, 0 invalid, 0 classified equivalent. Score 8/8 for this suite. Corrupted-input checks were counted separately. |
| Failure handling | All ten invalid configurations, unwritable output, missing images and altered task data cases exited nonzero. See failures.json for each reason and code. |
| Credential audit | Docker image configs and layer file contents scanned for both configured credential values, sensitive filenames and model weight files. No matches. This is a targeted scan. No cloud requests or API charges. |
| Application | All seven pages opened in headless Microsoft Edge. A fresh gallery displayed decoded images and verified answers. Downloaded ZIP persisted across restart, HTTP 200, 263,530 bytes. Capability Analysis and Explorer used the original recorded 100-task panel. |
| Host Ollama | The API container discovered qwen3-vl:4b-instruct-q4_K_M through host.docker.internal. Discovery only. |

Source manifests, generated files and exact command logs are in [the evidence directory](../reproducibility/judge-final/). See release/checks.json, release-tests.log, release-mutations.json, failures.json, ui-verified.log, persistence.json, release-layer-audit.json and images.txt. Historical experimental artifacts were kept separate.

## Automated checks

```sh
docker run --rm --network none --entrypoint python visibench:judge -m pytest -q -ra -p no:cacheprovider tests/test_engine.py tests/test_questions.py tests/test_v2.py tests/test_submission.py tests/test_audit_regressions.py tests/test_evaluation.py tests/test_local_vlm.py
docker run --rm --network none -v visibench-output:/app/output --entrypoint python visibench:judge -m submission_tools.mutations /app/output/mutations-final
```

Use a fresh mutation output name on subsequent runs. The mutation runner keeps isolated copies and logs baseline and mutated results. Core tests exercise CPU generation, verification, frozen scoring and the local model input contract. Native API, cloud-fixture and research tests also require application dependencies or original experiment files. The optional GPU and masking tests require the ML environment. See [native ML instructions](../../visibench/LOCAL_TRAINING.md).

## Recorded and live evaluation

The replay command checks the sealed original task and prediction files, scorer version, original dataset fingerprint, exact ordered sample identities, image hashes, question and answer fields. It reruns the frozen scorer on raw responses, checks decisions against the original records, and prints metrics and breakdowns. The original full-source dataset fingerprint is preserved as provenance. The reduced export has its own SHA-256 seals. The 100-question historical panel scored 31/100 each for base and adapted SmolVLM, 57/100 for local Qwen and 67/100 for Gemini. Groq completed 57 and scored 34/57. The partial run has a different denominator.

Optional CPU build tested with `docker build -f Dockerfile.cpu -t visibench:cpu .`. It needs CPU ML wheels at build time. The following PowerShell invocation uses the same tested inference entrypoint with a fresh result destination:

```powershell
$weights = (Resolve-Path '.model-cache/753c1752602b5e739af7a7fa6947a635051897a3').Path
$task = Get-Content submission/model_evaluation/original_tasks.jsonl -TotalCount 1 | ConvertFrom-Json
docker run --rm --network none --cpus 4 --memory 6g -v "${weights}:/weights:ro" -v visibench-output:/app/output visibench:cpu --weights /weights --image "/app/submission/model_evaluation/$($task.image_path)" --question $task.question --output /app/output/cpu-first.json
```

Both live SmolVLM CPU requests succeeded with greedy decoding. The pie question returned “May” instead of “November” in 11.12 seconds. The table addition returned “103” instead of 2503 in 18.05 seconds. Score 0/2. Peak cgroup memory was 3,330,523,136 and 3,373,641,728 bytes respectively. Timing excludes load, recorded separately in cpu-scored.json. These two inputs establish execution feasibility only.

## Application, optional services and scope

Open http://127.0.0.1:8080 after Compose starts. Generated artifacts use the Compose interactive volume. `docker compose restart` preserves it. Historical tasks and prediction files are read-only to the API process. The app uses CPU dataset generation and the existing scorer. In the judge profile training is visibly unavailable. GPU execution and cloud inference retain their native workflows; those live modes were not exercised in this verification. Do not mount a credential file alone to enable cloud inference: any deployment enabling cloud providers must also share the official request ledgers, cache, account confirmation and pinned model revision configuration with the native evaluator. The default Compose app supplies none of these credentials. Native Windows launch instructions remain in the repository.

The application originally returned HTTP 500 for exported history because root-created JSONL files were private. Build-time permission repair now allows non-root reads. An initial shared-network-namespace deployment failed a restart test; the private Unix socket and loopback-only web publication fixed it. Generator metadata now emits POSIX paths. Existing Windows datasets retain their historical bytes. The optional CPU image uses an earlier verified judge layer from this session and its own tested inference entrypoint. The CPU dependency tree is larger and has transitive dependencies resolved at build time. Exact cold-build timing, other architectures and external judges' hardware were not measured. The organizer's required invocation and requirement for live inference remain unconfirmed.

## Implementation inventory

Changed the root Dockerfile, .dockerignore, .gitignore, README, generator path serialization, judge demo CLI, host Ollama address configuration, packaged capability analysis, research runtime flags and two dashboard components. Added .gitattributes for sealed historical files, compose.yaml, deploy/ production images and proxy configuration, dashboard history preparation, browser checks, recorded-result checksum manifest and replay, failure-case and layer-audit scripts. Existing CPU image recipe, generator, independent verifier, scorer and production React application were reused.
