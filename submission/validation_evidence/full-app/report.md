# Production Docker verification

The production frontend listens on loopback port 8080. Its FastAPI backend runs inside Docker. The judge image still runs offline with its independent entrypoint. Launch the full application from PowerShell in the repository root with `.\deploy\start-full.ps1 gpu` or `.\deploy\start-full.ps1 cpu`.

## Build and storage

Docker image inspect returned 441,425,195 bytes for the judge image, 82,436,790 for the production frontend, 1,814,700,521 for the CPU backend and 11,974,933,232 for the GPU backend. These are logical image sizes. The GPU backend shares 11.97 GB with its runtime tag. The CPU backend shares 1.766 GB with its runtime. Build caches consume additional disk space. The model cache is mounted read-only. The repository's native virtual environments stay on the host.

## Functional evidence

- The browser opened all seven pages, generated a dataset, decoded the preview and downloaded a 575,098-byte ZIP. See browser.jsonl. task.json records different raw and question-rendered PNG hashes.
- CPU inference used real weights for the base model, smoke adapter and pilot general adapter. Each answered “3550.” to the Thursday comparison, whose verified answer was Catalog. Host Ollama returned “Catalog” in 30.76 seconds. See cpu-inference.json.
- The GPU study used 20 general and 20 targeted training examples, eight validation examples and 16 frozen held-out examples. Five BF16 optimizer updates per arm changed the adapter checksums while the frozen base digest stayed constant. Each adapter contains 819,200 trainable parameters and occupies 3,294,888 bytes on disk. General training took 37.75 seconds with validation loss 2.2884 and peak reserved memory 2,042,626,048 bytes. Targeted training took 30.58 seconds with validation loss 2.3161 and peak reserved memory 2,254,438,400 bytes.
- The base, general and targeted models each scored 3/16. Across these tasks no correctness decisions changed. See paired.json and adaptation/study-450f5212a51b. A separate real training job accepted cancellation at its optimizer boundary. The first check encountered HTTP 409 as the cancelled worker exited. The verification driver subsequently allowed a bounded retry.
- The native test suite recorded 155 passes and two optional ML skips in its core interpreter. Four dedicated production-profile tests passed separately. frontend.log records the production build.
- Offline judge execution generated eight images and verified 24 questions. Historical replay reproduced the stored diagnostic counts in replay.json. Neither operation performed inference.
- Both provider credentials were detected locally. Only the backend mounts the credential file, read-only. No cloud requests were issued. The image config and layer scan found neither configured credential value nor flagged credential files in any of the four images. See layer-scan.json. Live cloud authorization and remote model availability require an explicit request.
- A native process held a temporary resource lease in the shared bind mount. The Linux worker attempting the same lease received FileExistsError. Interrupted workers can leave a stale marker, as documented in the README.

## Implementation files

- compose.full.yaml, compose.gpu.yaml, compose.cloud.yaml
- deploy/Dockerfile.ml, deploy/Dockerfile.full, deploy/start-full.ps1
- api/ml_runtime.py, api/workspace.py, api/inference.py, api/adaptation.py, api/studio.py
- frontend/src/components/Playground.tsx
- visibench/models/adapter.py, visibench/models/gpu_guard.py, visibench/evaluation/storage.py, visibench/evaluation/cloud_run.py
- tests/test_production.py, deploy/check-full.py, deploy/check-training.py, README.md

Machine-readable evidence, logs and the browser transcript are in this directory. The study directory holds generated datasets, parameter digests, optimizer histories, adapters and the per-task held-out predictions.

## GPU restart and reload

The Docker BF16 backward probe returned gradients [1.0, 1.0] on the RTX 5060 Laptop GPU, compute capability 12.0, with torch 2.9.1+cu128 and CUDA 12.8. After a Compose restart, the app loaded the base, smoke and pilot targeted configurations. On the same Thursday question each returned “3550.” and received an incorrect score. Reported inference latencies were 14.04, 5.04 and 3.45 seconds respectively. A further request selected the newly trained targeted adapter by its study ID. Its reported SHA-256 matched the training artifact. Its answer “Category.” to a new open-ended question remained unscored. See gpu-hardware.txt, gpu-inference.json and restart-custom.json.
The optional native ML test run in the CUDA environment completed with 4 passed in 52.65s. See native-ml-tests.log.
