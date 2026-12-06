"""Read the actual text and geometry from a byte-identical renderer replay."""
from dataclasses import dataclass, fields
from decimal import Decimal as D
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from itertools import combinations
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.text import Text

from ..generators import GENERATORS, base
from ..schemas import Sample


class Ineligible(ValueError):
    pass


@dataclass
class View:
    categories: tuple
    series: tuple
    unit: str
    exact: dict  # series -> tuple of printed decimals only
    geometry: dict  # series -> endpoints in pixels, or wedge span in degrees
    margin: int
    kind: str
    subtype: str


def require(condition, reason):
    if not condition:
        raise Ineligible(reason)


def inspect(fig, sample):
    ax = fig.axes[0]
    cats, names = tuple(sample.categories), tuple(sample.series)
    kind, sub = sample.visual_type, sample.subtype
    canvas = FigureCanvasAgg(fig)
    canvas.draw()
    renderer = canvas.get_renderer()
    hidden = set()
    for axis in (ax.xaxis, ax.yaxis):
        low, high = sorted(axis.get_view_interval())
        for tick in (*axis.get_major_ticks(), *axis.get_minor_ticks()):
            if kind in {"table","pie"} or not low-1e-9 <= tick.get_loc() <= high+1e-9:
                hidden.update((tick.label1,tick.label2))
    boxes = [text.get_window_extent(renderer) for text in fig.findobj(Text)
             if text not in hidden and text.get_visible() and text.get_text().strip()]
    boundary = fig.bbox.padded(1)
    require(all(boundary.contains(b.x0,b.y0) and boundary.contains(b.x1,b.y1) for b in boxes),"clipped text")
    require(not any(min(a.x1,b.x1)-max(a.x0,b.x0)>2 and min(a.y1,b.y1)-max(a.y0,b.y0)>2
                    for a,b in combinations(boxes,2)),"overlapping text")
    require(len(set(cats)) == len(cats) and all(cats) and all(names), "missing or repeated labels")
    require(sample.units and not isinstance(sample.units, dict), "incompatible units")
    exact, geometry = {}, {}
    texts = [t.get_text() for t in ax.texts if t.get_visible()]
    legend = ax.get_legend()
    labels = [t.get_text() for t in legend.get_texts()] if legend else []
    if kind == "table":
        cells = ax.tables[0].get_celld()
        for cell in cells.values():
            inner = cell.get_text().get_window_extent(renderer)
            outer = cell.get_window_extent(renderer)
            require(outer.contains(inner.x0,inner.y0) and outer.contains(inner.x1,inner.y1),"table cell overflow")
        require([cells[i, 0].get_text().get_text() for i in range(1,len(cats)+1)] == list(cats), "table rows")
        require(f"Unit: {sample.units}" in texts, "unit absent")
        for j, name in enumerate(names, 1):
            require(cells[0,j].get_text().get_text() == name, "column absent")
            exact[name] = tuple(D(cells[i,j].get_text().get_text()) for i in range(1,len(cats)+1))
    elif kind == "pie":
        require(len(names) == 1 and len(ax.patches) == len(cats), "pie dimensions")
        require(any(names[0] in t and sample.units in t for t in texts), "pie series absent")
        geometry[names[0]] = tuple(abs(w.theta2-w.theta1) for w in ax.patches)
        observed = []
        if labels:
            require(len(labels) == len(cats), "pie legend dimensions")
            for cat, label in zip(cats, labels):
                require(label == cat or label.startswith(cat+"  "), "pie label absent")
                if label != cat:
                    observed.append(D(label[len(cat):].strip().removesuffix("%")))
        else:
            require(all(cat in texts for cat in cats), "pie category absent")
            observed = [D(t[:-1]) for t in texts if t.endswith("%")]
        if observed:
            require(len(observed) == len(cats), "incomplete percentages")
            exact[names[0]] = tuple(observed)
    else:
        horizontal = sub == "horizontal"
        ticks = ax.get_yticklabels() if horizontal else ax.get_xticklabels()
        require(tuple(t.get_text() for t in ticks) == cats and labels == list(names), "legend or category absent")
        require(sample.units in (ax.get_xlabel() if horizontal else ax.get_ylabel()), "axis unit absent")
        for j, name in enumerate(names):
            if kind == "line":
                points = ax.lines[j].get_xydata()
            else:
                patches = ax.containers[j].patches
                if sub == "stacked":
                    require(all(p.get_height()>=0 for p in patches),"mixed-sign stack")
                points = [(p.get_x()+p.get_width(), p.get_y()+p.get_height()) for p in patches]
            geometry[name] = tuple(ax.transData.transform(points)[:, 0 if horizontal else 1])
            if texts:
                require(len(texts) == len(names)*len(cats), "partial annotations")
                exact[name] = tuple(D(t) for t in texts[j*len(cats):(j+1)*len(cats)])
    if sample.style.get("version")=="2.0":
        for name,observed in exact.items():
            vals=sample.series[name]
            expected=(tuple(D(f"{100*x/sum(vals):.0f}") for x in vals) if kind=="pie"
                      else tuple(D(str(x)) for x in vals))
            require(observed==expected,"printed values differ from structured data")
    return View(cats,names,"%" if kind=="pie" else sample.units,exact,geometry,
                16 if kind=="pie" else 12,kind,sub)


def visible(record, image):
    require(sha256(image.read_bytes()).hexdigest() == record["image_sha256"], "source image hash mismatch")
    require(record["generator_version"] in {"0.1.2","2.0"}, "unsupported renderer version")
    if record["generator_version"]=="2.0":
        require(record["style"].get("version")=="2.0","renderer version mismatch")
    require(isinstance(record["units"],str) and record["units"] and
            all(unit==record["units"] for unit in record.get("series_units",{}).values()),"incompatible units")
    sample = Sample(**{f.name:record[f.name] for f in fields(Sample)})
    observed = []
    with TemporaryDirectory() as directory:
        path = Path(directory)/image.name
        token = base.render_observer.set(lambda fig, sample: observed.append(inspect(fig,sample)))
        try:
            GENERATORS[sample.visual_type](sample,path)
        finally:
            base.render_observer.reset(token)
        require(sha256(path.read_bytes()).hexdigest()==record["image_sha256"], "renderer replay hash mismatch")
    return observed[0]

