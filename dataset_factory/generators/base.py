"""Common headless rendering helpers."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from itertools import combinations
from contextvars import ContextVar

# Optional observer for offline inspection of the final figure.
render_observer = ContextVar("render_observer", default=None)
from matplotlib.colors import to_rgb


def luminance(color):
    channels = [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4
                for x in to_rgb(color)]
    return sum(x * w for x, w in zip(channels, (.2126, .7152, .0722)))


def contrast_ratio(first, second):
    low, high = sorted((luminance(first), luminance(second)))
    return (high + .05) / (low + .05)


def contrast_text(background):
    return max(("#000000", "#ffffff"), key=lambda color: contrast_ratio(color, background))


def line_color(color, background):
    rgb = to_rgb(color)
    target = 0 if contrast_text(background) == "#000000" else 1
    while contrast_ratio(rgb, background) < 3:
        rgb = tuple(.85 * channel + .15 * target for channel in rgb)
    return rgb


def legend(ax, sample, count):
    alignment = {"upper left": ("lower left", 0), "upper right": ("lower right", 1)}
    loc, x = alignment.get(sample.style["legend_position"], ("lower center", .5))
    ax.legend(loc=loc, bbox_to_anchor=(x, 1.0), ncol=count, frameon=False,
              fontsize=sample.style["font_size"] - 1, labelcolor=sample.style["foreground"])


def overlaps(boxes, gap=0):
    return any(min(a.x1, b.x1) - max(a.x0, b.x0) > -gap and
               min(a.y1, b.y1) - max(a.y0, b.y0) > -gap for a, b in combinations(boxes, 2))

def figure(sample, figsize=None):
    w,h=sample.resolution
    style=sample.style
    fig,ax=plt.subplots(figsize=(w/100,h/100),dpi=100)
    fig.patch.set_facecolor(style["background"]); ax.set_facecolor(style["background"])
    ax.tick_params(colors=style["foreground"],labelsize=style["font_size"])
    for sp in ax.spines.values(): sp.set_color(style["foreground"])
    ax.title.set_color(style["foreground"]); ax.xaxis.label.set_color(style["foreground"]); ax.yaxis.label.set_color(style["foreground"])
    if style["grid"]: ax.grid(True,alpha=style["grid_alpha"],color=style["foreground"])
    ax.set_axisbelow(True)
    return fig,ax

def finish(fig, sample, path):
    st=sample.style
    ax = fig.axes[0]
    fig.suptitle(sample.title, fontsize=st["title_size"], fontweight="bold",
                 color=st["foreground"], y=1 - 12 / sample.resolution[1])
    rect = (.025, .025, .98, .98)
    if st.get("version")=="2.0":
        from ..v2_style import compose
        rect=compose(fig,ax,sample)
    try:
        if sample.visual_type in ("bar", "line"):
            for annotation in ax.texts:
                annotation.set_in_layout(False)
        fig.tight_layout(rect=rect)
        if sample.visual_type in ("bar", "line") and sample.subtype != "horizontal":
            ticks = ax.get_xticklabels()
            fig.canvas.draw()
            renderer = fig.canvas.get_renderer()
            if overlaps([tick.get_window_extent(renderer) for tick in ticks], gap=3):
                for tick in ticks:
                    tick.set_rotation(65)
                    tick.set_ha("right")
                    tick.set_rotation_mode("anchor")
                fig.tight_layout(rect=rect)
                fig.canvas.draw()
                if overlaps([tick.get_window_extent(renderer) for tick in ticks], gap=3):
                    for tick in ticks:
                        tick.set_rotation(90)
                    fig.tight_layout(rect=rect)
        if sample.visual_type in ("bar", "line") and ax.texts:
            fig.canvas.draw()
            renderer = fig.canvas.get_renderer()
            boxes = [text.get_window_extent(renderer) for text in ax.texts]
            if overlaps(boxes, gap=2) or any(
                    box.x0 < ax.bbox.x0 or box.x1 > ax.bbox.x1 or
                    box.y0 < ax.bbox.y0 or box.y1 > ax.bbox.y1 for box in boxes):
                for text in list(ax.texts):
                    text.remove()
                st["annotate"] = False
        if st.get("version")=="2.0":
            from ..qa.visibility import inspect
            inspect(fig,sample)
        fmt = "jpeg" if sample.image_format.lower() in ("jpg", "jpeg") else sample.image_format.lower()
        fig.savefig(path, dpi=100, facecolor=st["background"], format=fmt, bbox_inches=None)
        observer = render_observer.get()
        if observer is not None:
            observer(fig, sample)
    finally:
        plt.close(fig)

def render_bar(sample,path):
    fig,ax=figure(sample); cats=sample.categories; series=sample.series; names=list(series); colors=sample.style["palette"]
    subtype=sample.subtype; n=len(cats); k=len(names); x=range(n); width=sample.style["bar_width"]
    value_label = sample.units if sample.y_label == sample.units else f"{sample.y_label} ({sample.units})"
    if subtype=="horizontal":
        for j,s in enumerate(names): ax.barh([i+(j-(k-1)/2)*width/k for i in x],series[s],height=width/k,color=colors[j%len(colors)],label=s)
        ax.set_yticks(list(x),cats); ax.set_ylabel(sample.x_label or "Category"); ax.set_xlabel(value_label); ax.invert_yaxis()
    elif subtype=="stacked":
        base=[0.0]*n
        for j,s in enumerate(names):
            vals=series[s]; ax.bar(x,vals,bottom=base,width=width,color=colors[j%len(colors)],label=s); base=[a+b for a,b in zip(base,vals)]
        ax.set_ylabel(value_label)
    elif subtype=="grouped" or k>1:
        for j,s in enumerate(names): ax.bar([i+(j-(k-1)/2)*width/k for i in x],series[s],width=width/k,color=colors[j%len(colors)],label=s)
        ax.set_ylabel(value_label)
    else:
        ax.bar(x,series[names[0]],width=width,color=colors[0],label=names[0]); ax.set_ylabel(value_label)
    if subtype != "horizontal":
        ax.set_xticks(list(x), cats, rotation=sample.style["rotation"])
    if subtype != "stacked":
        ax.margins(**({"x": .16} if subtype == "horizontal" else {"y": .14}))
    if sample.style["annotate"] and subtype!="stacked":
        for container in ax.containers:
            ax.bar_label(container, fmt="%g", fontsize=max(8, sample.style["font_size"]-1),
                         padding=3, color=sample.style["foreground"])
    else:
        sample.style["annotate"] = False
    legend(ax, sample, k)
    if subtype!="horizontal": ax.set_xlabel(sample.x_label or "Category")
    finish(fig,sample,path)

def render_line(sample,path):
    fig,ax=figure(sample); x=range(len(sample.categories)); colors=sample.style["palette"]
    styles=["-","--",":","-."]
    annotate = sample.style["annotate"] and len(sample.categories) <= 7
    sample.style["annotate"] = annotate
    ax.margins(x=.08, y=.14)
    for j,(name,vals) in enumerate(sample.series.items()):
        ink = line_color(colors[j % len(colors)], sample.style["background"])
        ax.plot(x,vals,color=ink,linewidth=sample.style["line_width"],marker=sample.style["marker"],markersize=4,linestyle=styles[j%len(styles)],label=name)
        if annotate:
            for xx,v in zip(x,vals): ax.annotate(f"{v:g}",(xx,v),xytext=(0,5),textcoords="offset points",ha="center",fontsize=sample.style["font_size"]-2,color=sample.style["foreground"])
    ax.set_xticks(list(x),sample.categories,rotation=sample.style["rotation"]); ax.set_xlabel(sample.x_label or "Period"); ax.set_ylabel(sample.units if sample.y_label == sample.units else f"{sample.y_label} ({sample.units})")
    legend(ax, sample, len(sample.series))
    finish(fig,sample,path)

def render_pie(sample,path):
    if len(sample.series) != 1:
        raise ValueError("Pie charts require exactly one series")
    fig,ax=figure(sample); ax.grid(False)
    name, vals = next(iter(sample.series.items()))
    labels=sample.categories
    pct=[v/sum(vals)*100 for v in vals]
    shown=[f"{p:.0f}%" for p in pct] if sample.style["annotate"] else []
    explode=[.045 if sample.subtype=="exploded" and i==int(max(range(len(vals)),key=vals.__getitem__)) else 0 for i in range(len(vals))]
    colors = list(dict.fromkeys([*sample.style["palette"], "#a05ab0", "#7c5d3a", "#567b30"]))
    # Inline labels are reserved for evenly separated slices with short names.
    inline = len(labels) <= 4 and min(pct) >= 14 and max(map(len, labels)) <= 12
    percentages = iter(shown)
    wedges, texts, *annotation_groups = ax.pie(
        vals, labels=labels if inline else None, colors=colors,
        startangle=sample.style.get("start_angle", 90),
        counterclock=sample.style.get("counterclock", True), explode=explode,
        autopct=(lambda _: next(percentages)) if inline and shown else None,
        pctdistance=.78 if sample.subtype == "doughnut" else .68,
        wedgeprops={"edgecolor": sample.style["background"], "linewidth": 1.3,
                    "width": .62 if sample.subtype == "doughnut" else 1})
    for text in texts:
        text.set_color(sample.style["foreground"])
        text.set_fontsize(sample.style["font_size"])
    if annotation_groups:
        for text, wedge in zip(annotation_groups[0], wedges):
            text.set_color(contrast_text(wedge.get_facecolor()[:3]))
            text.set_fontsize(sample.style["font_size"])
    if not inline:
        legend_labels = [f"{label}  {p}" for label, p in zip(labels, shown)] if shown else labels
        portrait = sample.resolution[1] > sample.resolution[0]
        placement = {"loc": "upper center", "bbox_to_anchor": (.5, -.045), "ncol": 2} if portrait else {
            "loc": "center left", "bbox_to_anchor": (1, .5)}
        ax.legend(wedges, legend_labels, **placement,
                  frameon=False, labelcolor=sample.style["foreground"],
                  fontsize=sample.style["font_size"])
    ax.text(.5, .01, f"{name} · {sample.units}", transform=ax.transAxes,
            ha="center", color=sample.style["foreground"], fontsize=sample.style["font_size"])
    ax.set_aspect("equal"); finish(fig,sample,path)

def render_table(sample,path):
    fig,ax=figure(sample); ax.axis("off"); ax.grid(False)
    names=list(sample.series); rows=[[cat]+[sample.series[s][i] for s in names] for i,cat in enumerate(sample.categories)]
    collabels=["Category"]+names
    celltext=[[str(r[0])]+[f"{v:g}" for v in r[1:]] for r in rows]
    table=ax.table(cellText=celltext,colLabels=collabels,loc="center",cellLoc="center",colLoc="center",bbox=[.02,.08,.96,.88])
    table.auto_set_font_size(False); table.set_fontsize(max(7,sample.style["font_size"]-1))
    for (r,c),cell in table.get_celld().items():
        cell.set_edgecolor(sample.style["foreground"]); cell.set_linewidth(.65)
        cell.set_text_props(color=sample.style["foreground"])
        if r==0: cell.set_facecolor(sample.style["palette"][0]); cell.set_text_props(weight="bold",color=contrast_text(sample.style["palette"][0]))
        else: cell.set_facecolor(sample.style["background"] if r%2 else sample.style["palette"][0]+"22")
    ax.text(.02, .025, f"Unit: {sample.units}", transform=ax.transAxes,
            color=sample.style["foreground"], fontsize=sample.style["font_size"])
    finish(fig,sample,path)
