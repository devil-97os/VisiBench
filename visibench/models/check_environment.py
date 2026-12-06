"""GPU and real CUDA autograd preflight. No CPU training fallback."""
import importlib.metadata as meta
import platform
import shutil
import subprocess
import sys
import psutil
import torch
from visibench.common import ROOT, dump


def memory():
    torch.cuda.synchronize()
    free,total=torch.cuda.mem_get_info()
    return {"allocated":torch.cuda.memory_allocated(),"reserved":torch.cuda.memory_reserved(),
            "peak_allocated":torch.cuda.max_memory_allocated(),"peak_reserved":torch.cuda.max_memory_reserved(),
            "device_free":free,"device_total":total}


def main():
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA device unavailable")
    device=torch.cuda.get_device_properties(0)
    arch=torch.cuda.get_arch_list()
    if (device.major,device.minor)==(12,0) and "sm_120" not in arch:
        raise RuntimeError(f"PyTorch lacks native sm_120 kernels: {arch}")
    dtype=torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    x=torch.ones((32,32),device="cuda",dtype=dtype,requires_grad=True)
    (x@x).float().mean().backward()
    if not torch.isfinite(x.grad).all() or not x.grad.abs().sum(): raise RuntimeError("CUDA backward failed")
    report={"os":platform.platform(),"python":sys.version,"torch":torch.__version__,"cuda":torch.version.cuda,
            "arch_list":arch,"device":device.name,"capability":[device.major,device.minor],
            "vram_bytes":device.total_memory,"bf16_supported":torch.cuda.is_bf16_supported(),
            "autograd_gradient_norm":float(x.grad.float().norm()),"ram":dict(psutil.virtual_memory()._asdict()),
            "disk_free":shutil.disk_usage(ROOT).free,"packages":{d.metadata["Name"]:d.version for d in meta.distributions()},
            "nvidia_smi":subprocess.check_output(["nvidia-smi"],text=True,errors="replace")}
    dump("environment.json",report)
    print(device.name,torch.__version__,torch.version.cuda,report["autograd_gradient_norm"])


if __name__=="__main__":
    main()

