# Local SmolVLM feasibility experiment

Use the dataset interpreter from Phase 2 for image generation and verification. Use a separate Python 3.11 environment for inference and training. The scripts resolve paths from the repository and write experiment artifacts under `experiments/smoke_test`. The model loader uses the verified local snapshot in `.model-cache/<revision>` or fetches the same pinned revision from Hugging Face. Inference and training require CUDA.

## Windows PowerShell

Run from `F:\AI`.

```powershell
.\.venv\Scripts\python.exe -m visibench.adapt.prepare
py -3.11 -m venv .venv-ml
.\.venv-ml\Scripts\python.exe -m pip install torch==2.9.1 torchvision==0.24.1 --index-url https://download.pytorch.org/whl/cu128
.\.venv-ml\Scripts\python.exe -m pip install -r requirements-ml.txt
.\.venv-ml\Scripts\python.exe -m visibench.models.check_environment
.\.venv-ml\Scripts\python.exe -m visibench.models.smoke_inference
.\.venv-ml\Scripts\python.exe -m visibench.adapt.smoke_train
.\.venv-ml\Scripts\python.exe -m visibench.adapt.verify_adapter
.\.venv\Scripts\python.exe -m pytest tests -q
.\.venv-ml\Scripts\python.exe -m pytest visibench/adapt/test_smoke.py -q
```

## Ubuntu Bash

Use the preserved source images and prepared conversation exports. The QA replay gate depends on the original plotting and font environment. On another installation, regenerate and verify both images and questions there if byte-identical image replay is unavailable. Select a local supported Python installation for the ML environment.

```bash
python3 -m venv .venv-ml
source .venv-ml/bin/activate
python -m pip install torch==2.9.1 torchvision==0.24.1 --index-url https://download.pytorch.org/whl/cu128
python -m pip install -r requirements-ml.txt
python -m visibench.models.check_environment
python -m visibench.models.smoke_inference
python -m visibench.adapt.smoke_train
python -m visibench.adapt.verify_adapter
python -m pytest visibench/adapt/test_smoke.py -q
```

## Data and protocol

Preparation checks source fingerprints across the diagnostic corpus, existing held-out manifests, train, and validation. It calls the existing image and QA pipelines with new split-specific seeds, validates the exports, and selects at most one easy extraction or comparison per image. Data generation may produce extra source images to meet the requested quotas. The saved training manifest identifies the exact QA records used. The trainer reads only the named training and validation exports. Before use it checks split, image hash, sample ID, question and answer against the source manifests.

Model revision and processor settings are in `model_revision.json` and `processor_before.json`. The published processor splits the input into 512-pixel tiles. This run caps its initial long edge at 768 and retains native splitting and the global view. Each invocation records the pixel tensor dimensions and visual token count. The official template renders both the question prompt and the full training turn. The trainer checks their actual token prefix, masks all positions outside the assistant's answer, and decodes the supervised IDs back to the exact supplied answer. FP16 uses gradient scaling when BF16 is unavailable.

The baseline and adapted commands load the same ordered diagnostic panel. Only image and question are passed to the adapter. Decoding returns the generated continuation and preserves its raw text. The result recorder joins the expected answer afterward. Each command writes its fixed, named run artifacts. Repeating training replaces the smoke adapter and history. Preserve the experiment directory before running a separate trial.

The training history logs all microbatch losses, gradient norms and elapsed time. Parameter digests cover every frozen parameter and the entire trainable adapter before and after optimization. Adapter verification compares every serialized tensor to PEFT state and repeats the inference panel in a new interpreter.

[Official model and license](https://huggingface.co/HuggingFaceTB/SmolVLM-500M-Instruct) · [Pinned configuration](https://huggingface.co/HuggingFaceTB/SmolVLM-500M-Instruct/blob/753c1752602b5e739af7a7fa6947a635051897a3/config.json) · [Model-family tutorial](https://github.com/huggingface/smollm/blob/main/vision/finetuning/Smol_VLM_FT.ipynb) · [Smaller model family](https://huggingface.co/blog/smolervlm) · [Official PyTorch wheel matrix](https://pytorch.org/get-started/previous-versions/)

