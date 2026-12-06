"""Build and inspect the VisiBench audit corpus. Run with python -m testing.audit OUTPUT."""
import argparse
from collections import Counter
from dataclasses import fields
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.colors import to_rgb
from PIL import Image, ImageDraw, ImageFont

from dataset_factory.config import GenerationConfig, SIZES, TYPES
from dataset_factory.domains import DOMAINS
from dataset_factory.generators import GENERATORS, base
from dataset_factory.pipeline import generate
from dataset_factory.schemas import Sample
from dataset_factory.style_engine import FAMILIES
from dataset_factory.validator import fingerprint, validate_dataset


def dump(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding="utf-8")


def inspect_artists(fig, record):
    ax = fig.axes[0]
    names = list(record["series"])
    values = list(record["series"].values())
    categories = record["categories"]
    kind, subtype = record["visual_type"], record["subtype"]
    assert record["raw_values"] == record["display_values"] == record["series"]
    if kind == "bar":
        bottoms = np.zeros(len(categories))
        for container, expected in zip(ax.containers, values, strict=True):
            patches = container.patches
            horizontal = subtype == "horizontal"
            np.testing.assert_allclose([p.get_width() if horizontal else p.get_height() for p in patches], expected)
            np.testing.assert_allclose([p.get_x() if horizontal else p.get_y() for p in patches], bottoms)
            if subtype == "stacked":
                bottoms += expected
        ticks = ax.get_yticklabels() if subtype == "horizontal" else ax.get_xticklabels()
        assert [tick.get_text() for tick in ticks] == categories
        if subtype == "stacked":
            np.testing.assert_allclose(bottoms, np.sum(values, axis=0))
        limits = ax.get_xlim() if subtype == "horizontal" else ax.get_ylim()
        ends = bottoms if subtype == "stacked" else np.ravel(values)
        assert min(limits) <= min(0, min(ends)) <= max(ends) <= max(limits)
        if ax.texts:
            assert len(ax.texts) == sum(map(len, values))
            np.testing.assert_allclose([float(t.get_text()) for t in ax.texts], np.ravel(values))
    if kind == "line":
        for line, expected in zip(ax.lines, values, strict=True):
            np.testing.assert_allclose(line.get_xdata(), range(len(categories)))
            np.testing.assert_allclose(line.get_ydata(), expected)
            if record["generator_version"] == "0.1.2":
                assert base.contrast_ratio(line.get_color(), ax.get_facecolor()[:3]) >= 3
        assert [tick.get_text() for tick in ax.get_xticklabels()] == categories
        assert min(ax.get_ylim()) <= min(map(min, values)) <= max(map(max, values)) <= max(ax.get_ylim())
        if ax.texts:
            assert len(ax.texts) == sum(map(len, values))
            np.testing.assert_allclose([float(t.get_text()) for t in ax.texts], np.ravel(values))
    if kind in ("bar", "line") and len(names) > 1:
        assert [item.get_text() for item in ax.get_legend().get_texts()] == names
    if kind == "pie":
        wedges = ax.patches
        expected = np.array(values[0]) / sum(values[0])
        np.testing.assert_allclose([abs(w.theta2 - w.theta1) / 360 for w in wedges], expected, atol=2e-7)
        assert all(w.width == 1 for w in wedges) if subtype != "doughnut" else all(w.width < 1 for w in wedges)
        pie_legend = ax.get_legend()
        labels = [text.get_text() for text in pie_legend.get_texts()] if pie_legend else [text.get_text() for text in ax.texts]
        for category in categories:
            assert any(label == category or label.startswith(f"{category}  ") for label in labels)
        visible = [float(text.split("%")[0].split()[-1]) for text in labels if text.endswith("%")]
        if pie_legend and not visible:
            visible = [float(text.get_text()[:-1]) for text in ax.texts if text.get_text().endswith("%")]
        assert visible == (record["displayed_percentages"] or [])
        if record["generator_version"] == "0.1.2":
            assert len({w.get_facecolor() for w in wedges}) == len(categories)
            annotations = [text for text in ax.texts if text.get_text().endswith("%")]
            for annotation, wedge in zip(annotations, wedges):
                assert base.contrast_ratio(annotation.get_color(), wedge.get_facecolor()[:3]) >= 4.5
    canvas = FigureCanvasAgg(fig)
    canvas.draw()
    renderer = canvas.get_renderer()
    problems = []
    if kind == "table":
        cells = ax.tables[0].get_celld()
        assert len(cells) == (len(categories) + 1) * (len(names) + 1)
        assert [cells[0, j + 1].get_text().get_text() for j in range(len(names))] == names
        for i, category in enumerate(categories, 1):
            assert cells[i, 0].get_text().get_text() == category
            for j, series in enumerate(values, 1):
                assert float(cells[i, j].get_text().get_text()) == series[i - 1]
        for cell in cells.values():
            outer, inner = cell.get_window_extent(renderer), cell.get_text().get_window_extent(renderer)
            if inner.x0 < outer.x0 or inner.x1 > outer.x1 or inner.y0 < outer.y0 or inner.y1 > outer.y1:
                problems.append(f"table cell overflow: {cell.get_text().get_text()}")
            if record["generator_version"] == "0.1.2":
                *rgb, alpha = cell.get_facecolor()
                bg = to_rgb(record["style"]["background"])
                composite = tuple(alpha * front + (1 - alpha) * back for front, back in zip(rgb, bg))
                assert base.contrast_ratio(cell.get_text().get_color(), composite) >= 4.5
    from matplotlib.text import Text

    hidden_ticks = set()
    for axis in (ax.xaxis, ax.yaxis):
        low, high = sorted(axis.get_view_interval())
        for tick in (*axis.get_major_ticks(), *axis.get_minor_ticks()):
            if kind not in ("bar", "line") or not (low - 1e-9 <= tick.get_loc() <= high + 1e-9):
                hidden_ticks.update((tick.label1, tick.label2))
    boxes = [(t.get_text(), t.get_window_extent(renderer)) for t in fig.findobj(Text)
             if t.get_visible() and t.get_text().strip() and t not in hidden_ticks]
    for label, box in boxes:
        if not fig.bbox.padded(1).contains(box.x0, box.y0) or not fig.bbox.padded(1).contains(box.x1, box.y1):
            problems.append(f"clipped: {label}")
    for (first, a), (second, b) in combinations(boxes, 2):
        if min(a.x1, b.x1) - max(a.x0, b.x0) > 2 and min(a.y1, b.y1) - max(a.y0, b.y0) > 2:
            problems.append(f"text overlap: {first} / {second}")
    return problems


def sheets(root, records):
    font = ImageFont.load_default(size=13)
    for kind in TYPES:
        group = [record for record in records if record["visual_type"] == kind]
        sheet = Image.new("RGB", (1600, 2300), "#e5e9ef")
        draw = ImageDraw.Draw(sheet)
        for index, record in enumerate(group):
            x, y = index % 5 * 320, index // 5 * 230
            with Image.open(root / record["image_path"]) as source:
                thumbnail = source.convert("RGB")
            thumbnail.thumbnail((310, 202), Image.Resampling.LANCZOS)
            sheet.paste(thumbnail, (x + (320 - thumbnail.width) // 2, y + (206 - thumbnail.height) // 2))
            width, height = record["resolution"]
            draw.text((x + 8, y + 209), f"{record['sample_id']}  {width}x{height}  {record['complexity']}",
                      font=font, fill="#1c2938")
        sheet.save(root / f"{kind}_contact_sheet.png")


def peak_working_set():
    import sys
    if sys.platform != "win32":
        import resource
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return peak if sys.platform == "darwin" else peak * 1024
    import ctypes
    from ctypes import wintypes

    class Counters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
            (name, ctypes.c_size_t) for name in (
                "peak", "current", "peak_paged", "paged", "peak_nonpaged",
                "nonpaged", "pagefile", "peak_pagefile")]

    kernel = ctypes.WinDLL("kernel32")
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    get_memory = ctypes.WinDLL("psapi").GetProcessMemoryInfo
    get_memory.argtypes = (wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD)
    get_memory.restype = wintypes.BOOL
    stats = Counters()
    stats.cb = ctypes.sizeof(stats)
    return stats.peak if get_memory(kernel.GetCurrentProcess(), ctypes.byref(stats), stats.cb) else None


def audit(root):
    root.mkdir(parents=True)
    records, reports = [], []
    start = perf_counter()
    for index, size in enumerate(SIZES.values()):
        batch = root / f"{size[0]}x{size[1]}"
        config = GenerationConfig(count=32 if index == 0 else 28, seed=362610 + index,
                                  difficulty="mixed", split="diagnostic",
                                  resolution=size, output=str(batch))
        report = generate(config)
        assert report["generated"] == config.count
        assert not validate_dataset(batch)
        reports.append(report)
        for line in (batch / "manifest.jsonl").read_text(encoding="utf-8").splitlines():
            record = json.loads(line)
            record["batch_sample_id"] = record["sample_id"]
            record["sample_id"] = f"{record['visual_type']}_{len(records) + 1:06d}"
            for key in ("image_path", "metadata_path"):
                record[key] = (Path(batch.name) / record[key]).as_posix()
            records.append(record)
    elapsed = perf_counter() - start
    peak = peak_working_set()
    storage = sum(path.stat().st_size for path in root.rglob("*") if path.is_file())
    coverage = {key: dict(Counter(key_fn(record) for record in records)) for key, key_fn in {
        "types": lambda r: r["visual_type"],
        "subtypes": lambda r: f"{r['visual_type']}/{r['subtype']}",
        "difficulty": lambda r: r["complexity"],
        "domains": lambda r: r["semantic_domain"],
        "styles": lambda r: r["style"]["family"],
        "sizes": lambda r: "x".join(map(str, r["resolution"])),
    }.items()}
    assert coverage["types"] == dict.fromkeys(TYPES, 50)
    assert set(coverage["domains"]) == set(DOMAINS) and set(coverage["styles"]) == set(FAMILIES)
    assert set(coverage["sizes"]) == set(SIZES) and set(coverage["difficulty"]) == {"easy", "medium", "hard"}
    assert len(coverage["subtypes"]) == 13, coverage["subtypes"]
    assert len({r["content_fingerprint"] for r in records}) == len({r["image_sha256"] for r in records}) == 200
    fields_to_use = {field.name for field in fields(Sample)}
    problems, numerical_failures, reproduced = {}, {}, 0
    sheets(root, records)
    original_finish = base.finish
    scratch = root / "_replay.png"
    for record in records:
        raw = json.loads((root / record["metadata_path"]).read_text(encoding="utf-8"))
        assert raw["sample_id"] == record["batch_sample_id"]
        assert raw["content_fingerprint"] == fingerprint({
            "visual_type": raw["visual_type"], "categories": raw["categories"], "series": raw["series"]})
        assert sha256((root / record["image_path"]).read_bytes()).hexdigest() == raw["image_sha256"]
        sample = Sample(**{key: raw[key] for key in fields_to_use})

        def after_render(fig, sample, path):
            original_finish(fig, sample, path)
            try:
                found = inspect_artists(fig, raw)
                if found:
                    problems[record["sample_id"]] = found
            except AssertionError as error:
                numerical_failures[record["sample_id"]] = str(error) or "artist assertion failed"

        with patch.object(base, "finish", after_render):
            GENERATORS[sample.visual_type](sample, scratch)
        reproduced += sha256(scratch.read_bytes()).hexdigest() == raw["image_sha256"]
    scratch.unlink()
    with (root / "audit_index.jsonl").open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    dump(root / "generation_performance.json", {
        "images": len(records), "wall_seconds": elapsed, "seconds_per_image": elapsed / len(records),
        "images_per_second": len(records) / elapsed, "peak_process_working_set_bytes": peak,
        "dataset_storage_bytes_before_audit_artifacts": storage,
        "rejected_attempts": sum(r["rejected"] for r in reports),
        "duplicate_attempts": sum(r["duplicates"] for r in reports),
        "scope": "Seven sequential pipeline batches, including previews and manifest validation. Excludes contact sheets and replay.",
    })
    dump(root / "audit_checks.json", {"coverage": coverage, "text_bbox_flags": problems,
                                     "artist_failures": numerical_failures, "identical_replays": reproduced})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    audit(parser.parse_args().output)
