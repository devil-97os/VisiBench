"""Generate one random VisiBench image into a fresh output directory."""
from datetime import datetime
from pathlib import Path
import secrets

from dataset_factory.config import GenerationConfig
from dataset_factory.pipeline import generate


def main() -> None:
    seed = secrets.randbits(32)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output = Path("datasets") / "random" / f"run_{stamp}_{seed:08x}"
    report = generate(GenerationConfig(
        count=1,
        visual_type="mixed",
        difficulty="mixed",
        seed=seed,
        output=str(output),
    ))
    if report["generated"] != 1:
        raise SystemExit("No image was generated; see generation_report.json in the output folder.")
    record = (output / "manifest.jsonl").read_text(encoding="utf-8").splitlines()[0]
    import json
    image_path = output / json.loads(record)["image_path"]
    print(f"Generated image: {image_path}")
    print(f"Metadata: {output / 'metadata'}")


if __name__ == "__main__":
    main()
