"""Pre-acceptance checks for metadata and rendered files."""
import json, math, hashlib
from pathlib import Path
from PIL import Image

def fingerprint(data):
    payload=json.dumps(data,sort_keys=True,separators=(",",":"),ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def equivalent_fingerprint(categories, series):
    """Identify the same labeled data across chart types and row/series order."""
    order = sorted(range(len(categories)), key=categories.__getitem__)
    return fingerprint({
        "categories": [categories[index] for index in order],
        "series": {name: [float(values[index]) for index in order] for name, values in series.items()},
    })

def validate_sample(sample,path):
    errors=[]
    if not sample.sample_id or not sample.categories: errors.append("missing sample id or categories")
    if any(len(v)!=len(sample.categories) for v in sample.series.values()): errors.append("series/category length mismatch")
    if any(not math.isfinite(float(v)) for vals in sample.series.values() for v in vals): errors.append("non-finite numeric value")
    if not sample.series or any(not name for name in sample.series):
        errors.append("missing series or series label")
    if sample.visual_type == "pie":
        if len(sample.series) != 1:
            errors.append("pie requires exactly one series")
        if any(value <= 0 for values in sample.series.values() for value in values):
            errors.append("pie values must be positive")
    try:
        with Image.open(path) as img:
            if img.size != tuple(sample.resolution): errors.append(f"dimensions {img.size} != {sample.resolution}")
            img.verify()
    except Exception as e: errors.append(f"image unreadable: {e}")
    return errors

def validate_dataset(directory):
    from dataclasses import fields
    from .schemas import Sample

    root = Path(directory).resolve()
    manifest = root / "manifest.jsonl"
    errors = []
    seen = {key: set() for key in ("sample_id", "content_fingerprint", "image_sha256")}
    sample_fields = {field.name for field in fields(Sample)}
    if not manifest.is_file():
        return ["manifest.jsonl is missing"]
    with manifest.open(encoding="utf-8") as stream:
        for line_no, line in enumerate(stream, 1):
            try:
                record = json.loads(line)
                sample = Sample(**{key: record[key] for key in sample_fields})
                image, metadata = [(root / record[key]).resolve() for key in ("image_path", "metadata_path")]
                if not image.is_relative_to(root) or not metadata.is_relative_to(root):
                    raise ValueError("image or metadata path escapes the dataset")
                row_errors = validate_sample(sample, image)
                with Image.open(image) as opened:
                    expected = "JPEG" if sample.image_format.lower() in ("jpg", "jpeg") else sample.image_format.upper()
                    if opened.format != expected:
                        row_errors.append("image format mismatch")
                if json.loads(metadata.read_text(encoding="utf-8")) != record:
                    row_errors.append("manifest and metadata differ")
                if hashlib.sha256(image.read_bytes()).hexdigest() != record["image_sha256"]:
                    row_errors.append("image SHA-256 mismatch")
                content = {"visual_type": sample.visual_type, "categories": sample.categories, "series": sample.series}
                if fingerprint(content) != record["content_fingerprint"]:
                    row_errors.append("content fingerprint mismatch")
                if sample.visual_type == "pie" and len(sample.series) == 1 and not row_errors:
                    values = next(iter(sample.series.values()))
                    percentages = [float(f"{value / sum(values) * 100:.0f}") for value in values] if sample.style["annotate"] else None
                    if record.get("displayed_percentages") != percentages:
                        row_errors.append("displayed pie percentage mismatch")
                for key, values_seen in seen.items():
                    if record[key] in values_seen:
                        row_errors.append(f"duplicate {key}")
                    values_seen.add(record[key])
                errors.extend(f"line {line_no}: {error}" for error in row_errors)
            except (AttributeError, OSError, TypeError, ValueError, KeyError) as error:
                errors.append(f"line {line_no}: {error}")
    if not seen["sample_id"] and not errors:
        errors.append("manifest has no records")
    return errors
