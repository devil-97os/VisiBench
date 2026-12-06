"""Generation configuration and validation."""
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
import yaml

TYPES = ("bar", "line", "pie", "table")
SPLITS = ("diagnostic", "train", "validation", "benchmark", "interactive")
SIZES = {"512x512": (512,512), "768x512": (768,512), "512x768": (512,768), "768x768": (768,768), "1024x768": (1024,768), "1024x1024": (1024,1024), "1280x720": (1280,720)}

@dataclass
class GenerationConfig:
    count: int = 100
    visual_type: str = "mixed"
    difficulty: str = "medium"
    seed: int = 42
    split: str = "train"
    output: str = "datasets/demo"
    domain: str = "mixed"
    resolution: tuple[int,int] = (768,512)
    image_format: str = "png"
    workers: int = 1
    overwrite: bool = False
    type_weights: dict[str,float] = field(default_factory=dict)
    styles: str = "random"
    annotations: bool | None = None
    max_attempts: int = 3
    generator_version: str = "0.1.2"
    submission_layout: bool = False

    def validate(self):
        if self.generator_version not in {"0.1.2","2.0"}: raise ValueError("unsupported generator version")
        if self.count < 1: raise ValueError("count must be positive")
        if self.visual_type not in (*TYPES,"mixed"): raise ValueError(f"visual_type must be one of {(*TYPES,'mixed')}")
        if self.difficulty not in ("easy","medium","hard","mixed"): raise ValueError("difficulty must be easy, medium, hard, or mixed")
        if self.split not in SPLITS: raise ValueError(f"split must be one of {SPLITS}")
        if self.image_format.lower() not in ("png","jpeg","jpg","webp"): raise ValueError("image_format must be png, jpeg, or webp")
        if min(self.resolution) < 256 or max(self.resolution) > 4096: raise ValueError("resolution dimensions must be between 256 and 4096")
        if self.workers < 1 or self.max_attempts < 1: raise ValueError("workers and max_attempts must be positive")
        if self.type_weights and (set(self.type_weights)-set(TYPES) or any(v < 0 for v in self.type_weights.values()) or sum(self.type_weights.values()) <= 0): raise ValueError("type_weights must have valid nonnegative visual type weights")
        return self

def load_config(path: str | Path) -> GenerationConfig:
    raw: dict[str,Any] = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    if "resolution" in raw:
        r=raw["resolution"]
        if isinstance(r,str): raw["resolution"] = SIZES.get(r, tuple(map(int,r.lower().split("x"))))
        else: raw["resolution"] = tuple(r)
    return GenerationConfig(**raw).validate()
