"""Seeded style families with readable defaults."""
import numpy as np

FAMILIES = {
 "corporate": ("#f7f8fa", "#172b4d", ["#2878b5","#45a778","#f2a541","#bd5a63"]),
 "spreadsheet": ("#ffffff", "#202124", ["#4285f4","#34a853","#fbbc04","#ea4335"]),
 "academic": ("#ffffff", "#222222", ["#355c7d","#6c9a8b","#c06c84","#d9a441"]),
 "minimalist": ("#ffffff", "#252525", ["#292929","#777777","#b0b0b0","#4f7cac"]),
 "dark_dashboard": ("#17202b", "#f1f4f8", ["#48cae4","#80ed99","#ffd166","#ff6b6b"]),
 "publication": ("#fbfaf8", "#242424", ["#4c78a8","#f58518","#54a24b","#e45756"]),
 "presentation": ("#fffaf3", "#302d3a", ["#7158e2","#17a589","#f39c12","#e74c3c"]),
 "infographic": ("#f4f7fb", "#19324d", ["#00a6a6","#f46036","#2e86ab","#f6ae2d"]),
 "pastel": ("#fffdfc", "#393646", ["#9bb8cd","#b8c0d9","#d9b8c4","#c8d5b9"]),
}

def make_style(rng: np.random.Generator, family: str="random"):
    names=list(FAMILIES)
    family=str(rng.choice(names)) if family=="random" else family
    if family not in FAMILIES: raise ValueError(f"Unknown style family: {family}")
    bg,fg,palette=FAMILIES[family]
    return {"family":family,"background":bg,"foreground":fg,"palette":palette,
            "figsize":None,"dpi":100,"font_size":int(rng.integers(9,13)),"title_size":int(rng.integers(13,19)),
            "grid":bool(rng.integers(0,2)),"grid_alpha":0.22,"bar_width":float(rng.uniform(.48,.78)),
            "line_width":float(rng.uniform(1.6,2.8)),"marker":str(rng.choice(["o","s","D","^"])),
            "legend_position":str(rng.choice(["best","upper right","upper left"])),"annotate":bool(rng.integers(0,2)),
            "rotation":int(rng.choice([0,0,20,35]))}
