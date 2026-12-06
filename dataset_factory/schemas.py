"""Serializable data models shared by generators and the pipeline."""
from dataclasses import asdict, dataclass, field
from typing import Any

@dataclass
class Sample:
    sample_id: str
    visual_type: str
    subtype: str
    semantic_domain: str
    title: str
    categories: list[str]
    series: dict[str, list[float]] = field(default_factory=dict)
    units: str = ""
    x_label: str = ""
    y_label: str = ""
    raw_values: Any = None
    display_values: Any = None
    complexity: str = "medium"
    style: dict[str, Any] = field(default_factory=dict)
    seeds: dict[str, int] = field(default_factory=dict)
    resolution: tuple[int, int] = (768, 512)
    image_format: str = "png"
    split: str = "train"

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["resolution"] = list(self.resolution)
        return d
