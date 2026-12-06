"""Discover the local inference interpreter without importing ML packages in FastAPI."""
from functools import lru_cache
import json
import os
import subprocess
import time

from api.workspace import ML
from visibench.common import CACHE


def runtime():
    if not ML.is_file():
        return None, "Start the full CPU or GPU application to enable SmolVLM"
    if not all((CACHE/name).is_file() for name in ("model.safetensors","config.json","preprocessor_config.json","tokenizer.json")):
        return None, "Mount the pinned SmolVLM checkpoint under .model-cache"
    return probe(str(ML), os.environ.get("VISIBENCH_DEVICE","auto"),int(time.monotonic()//300))


@lru_cache(maxsize=2)
def probe(python, requested, period):
    code = """import sys, json, torch
from pathlib import Path
from safetensors import safe_open
from peft import PeftModel
from transformers import Idefics3ForConditionalGeneration, AutoProcessor
AutoProcessor.from_pretrained(sys.argv[2],local_files_only=True,use_fast=False)
with safe_open(str(Path(sys.argv[2])/'model.safetensors'),framework='pt',device='cpu') as f:
    assert len(f.keys()) > 0
device='cpu'
if sys.argv[1]!='cpu' and torch.cuda.is_available():
    try:
        assert torch.cuda.get_device_capability()!=(12,0) or 'sm_120' in torch.cuda.get_arch_list()
        torch.ones(1,device='cuda').sum().item()
        device='cuda'
    except (RuntimeError,AssertionError): pass
print(json.dumps(device))"""
    try:
        result=subprocess.run([python,"-c",code,requested,str(CACHE)],capture_output=True,text=True,timeout=60,check=True)
        device=json.loads(result.stdout)
        return device, "CUDA acceleration" if device=="cuda" else "CPU inference"
    except (OSError,ValueError,subprocess.SubprocessError):
        return None, "ML interpreter failed its PyTorch, Transformers or PEFT preflight"
