"""Deterministic dataset generation and atomic metadata writes."""
import hashlib, json, time, uuid, logging, os
from collections import Counter
from pathlib import Path
import numpy as np
from PIL import Image, ImageOps, ImageDraw
from . import __version__
from .config import GenerationConfig, TYPES
from .domains import make_data, DOMAINS
from .style_engine import make_style
from .schemas import Sample
from .generators import GENERATORS
from .validator import equivalent_fingerprint, fingerprint, validate_sample
from .registry import Registry

LOG=logging.getLogger("visibench")
VERSION=__version__
SPLIT_NS={"diagnostic":101,"train":211,"validation":307,"benchmark":401,"interactive":503}
# Keep the previous seed mapping for standard and exploded pies. Seeds that
# formerly selected a doughnut now select a standard pie.
PIE_SUBTYPES = ("standard", "standard", "exploded")
SUBTYPES = {
    "bar": ("vertical", "horizontal", "grouped", "stacked"),
    "line": ("trend", "seasonal", "categorical"),
    "pie": PIE_SUBTYPES,
    "table": ("numerical", "mixed", "financial", "inventory"),
}

def derive_seed(master,split,index,stream):
    payload=f"visibench:{master}:{SPLIT_NS[split]}:{index}:{stream}".encode()
    return int.from_bytes(hashlib.sha256(payload).digest()[:8],"big")

def _atomic_json(path,obj):
    tmp=path.with_suffix(path.suffix+".tmp"); tmp.write_text(json.dumps(obj,indent=2,ensure_ascii=False),encoding="utf-8"); os.replace(tmp,path)

def generate(cfg: GenerationConfig):
    cfg.validate(); started=time.perf_counter(); root=Path(cfg.output); imgs=root/"images"; metas=root/"metadata"
    if cfg.generator_version=="2.0" and root.exists() and any(root.iterdir()):
        raise FileExistsError("V2 generation requires a fresh output directory")
    if root.exists() and any(root.iterdir()) and not cfg.overwrite: raise FileExistsError(f"Output directory is not empty: {root}. Pass --overwrite to replace.")
    if cfg.overwrite and root.exists():
        import shutil; shutil.rmtree(root)
    imgs.mkdir(parents=True,exist_ok=True); metas.mkdir(parents=True,exist_ok=True)
    registry=Registry(root); manifest=root/"manifest.jsonl"; manifest_tmp=manifest.with_suffix(".jsonl.tmp")
    config_record={**cfg.__dict__,"resolution":list(cfg.resolution)}
    if not cfg.submission_layout: config_record.pop("submission_layout")
    if cfg.generator_version==VERSION: config_record.pop("generator_version")
    _atomic_json(root/"generation_config.json",config_record)
    records=[]; rejected=0; dups=0; bytype=Counter(); bydiff=Counter(); bydomain=Counter(); fingerprints=set(); hashes=set()
    choices=np.array(TYPES)
    if cfg.visual_type!="mixed": choices=np.array([cfg.visual_type])
    weights=None
    if cfg.type_weights and cfg.visual_type=="mixed": weights=np.array([cfg.type_weights.get(t,0) for t in choices],dtype=float); weights/=weights.sum()
    if cfg.visual_type=="mixed" and weights is None:
        type_schedule=np.resize(choices,cfg.count)
        np.random.default_rng(derive_seed(cfg.seed,cfg.split,0,"type_schedule")).shuffle(type_schedule)
    else: type_schedule=None
    for i in range(cfg.count):
        visual_type=cfg.visual_type if cfg.visual_type!="mixed" else (str(type_schedule[i]) if type_schedule is not None else str(np.random.default_rng(derive_seed(cfg.seed,cfg.split,i,"type")).choice(choices,p=weights)))
        seeds={k:derive_seed(cfg.seed,cfg.split,i,k) for k in ("domain","data","style","layout","transform","difficulty")}
        difficulty=cfg.difficulty if cfg.difficulty!="mixed" else str(np.random.default_rng(seeds["difficulty"]).choice(["easy","medium","hard"]))
        requested_subtype = str(np.random.default_rng(seeds["layout"]).choice(SUBTYPES[visual_type]))
        accepted=None
        for attempt in range(cfg.max_attempts):
            domain_name=cfg.domain if cfg.domain!="mixed" else str(np.random.default_rng(seeds["domain"]).choice(list(DOMAINS)))
            actual_seeds = {**seeds, "data": seeds["data"] + attempt}
            name,title,cats,names,unit,data=make_data(domain_name,visual_type,difficulty,np.random.default_rng(actual_seeds["data"]),requested_subtype)
            style=make_style(np.random.default_rng(seeds["style"]),cfg.styles)
            if cfg.annotations is not None: style["annotate"]=cfg.annotations
            if visual_type=="pie":
                style["start_angle"]=int(np.random.default_rng(seeds["layout"]).integers(0,360)); style["counterclock"]=bool(np.random.default_rng(seeds["layout"]+1).integers(0,2))
            subtype = requested_subtype
            if visual_type=="bar" and len(names)==1 and subtype in ("grouped","stacked"): subtype="vertical"
            if visual_type=="bar" and subtype=="stacked" and any(v<0 for vals in data.values() for v in vals): subtype="vertical"
            if visual_type=="bar" and subtype=="vertical" and len(names)>1: subtype="grouped"
            sid=f"{visual_type}_{i+1:06d}"; png=imgs/f"{sid}.{cfg.image_format.lower()}"; mp=metas/f"{sid}.json"
            sample=Sample(sid,visual_type,subtype,name,title,cats,data,unit,"Category",unit,data,data,difficulty,style,actual_seeds,cfg.resolution,cfg.image_format,cfg.split)
            if cfg.generator_version=="2.0":
                from .v2_style import configure
                configure(sample,cfg.annotations)
                if cfg.submission_layout:
                    from .v2_style import submission_style
                    submission_style(sample)
                sid=sample.sample_id=f"v2_{cfg.seed}_{sid}"
                png=imgs/f"{sid}.{cfg.image_format.lower()}"
                mp=metas/f"{sid}.json"
            data_repr={"visual_type":visual_type,"categories":cats,"series":data}
            fp=fingerprint(data_repr)
            equivalent = equivalent_fingerprint(cats, data)
            if fp in fingerprints or registry.contains(fp, equivalent=equivalent): dups+=1; rejected+=1; continue
            try:
                GENERATORS[visual_type](sample,png)
                errs=validate_sample(sample,png)
                if errs: raise ValueError("; ".join(errs))
                image_hash=hashlib.sha256(png.read_bytes()).hexdigest()
                if image_hash in hashes or registry.contains(fp,image_hash): dups+=1; png.unlink(missing_ok=True); rejected+=1; continue
                axes = {"x": sample.x_label, "y": sample.y_label}
                if subtype == "horizontal":
                    axes = {"x": sample.y_label, "y": sample.x_label}
                elif visual_type in ("pie", "table"):
                    axes = {"x": "", "y": ""}
                record=sample.to_dict(); record.update({"generator_version":VERSION,"visual_domain":visual_type,"axis_labels":axes,"displayed_percentages":([float(f"{v/sum(data[names[0]])*100:.0f}") for v in data[names[0]]] if visual_type=="pie" and style["annotate"] else None),"image_path":(Path("images")/png.name).as_posix(),"metadata_path":(Path("metadata")/mp.name).as_posix(),"content_fingerprint":fp,"image_sha256":image_hash})
                record["raw_values"]=data; record["display_values"]=data
                record["generator_version"]=cfg.generator_version
                _atomic_json(mp,record); accepted=(record,fp,image_hash,equivalent); break
            except Exception as e:
                import matplotlib.pyplot as plt
                plt.close("all")
                png.unlink(missing_ok=True); rejected+=1; LOG.warning("Rejected %s attempt %d: %s",sid,attempt+1,e)
        if accepted is None: continue
        record,fp,image_hash,equivalent=accepted; records.append(record); fingerprints.add(fp); hashes.add(image_hash); registry.add(fp,image_hash,equivalent)
        bytype[visual_type]+=1; bydiff[difficulty]+=1; bydomain[name]+=1
    with manifest_tmp.open("w",encoding="utf-8") as f:
        for r in records: f.write(json.dumps(r,ensure_ascii=False,separators=(",",":"))+"\n")
    os.replace(manifest_tmp,manifest)
    elapsed=time.perf_counter()-started
    report={"requested":cfg.count,"generated":len(records),"rejected":rejected,"duplicates":dups,"generation_time_seconds":round(elapsed,3),"images_per_second":round(len(records)/elapsed,3) if elapsed else 0,"by_visual_type":dict(bytype),"by_difficulty":dict(bydiff),"by_semantic_domain":dict(bydomain),"resolution_distribution":{f"{cfg.resolution[0]}x{cfg.resolution[1]}":len(records)},"validation_failures":cfg.count-len(records)}
    _atomic_json(root/"generation_report.json",report); _contact_sheet(root,records)
    if len(records)<cfg.count: LOG.error("Generated %d/%d samples; see report for rejections",len(records),cfg.count)
    return report

def _contact_sheet(root,records,max_n=24):
    if not records: return
    chosen=records[:max_n]; thumbs=[]
    for r in chosen:
        p=root/r["image_path"]
        try:
            im=Image.open(p).convert("RGB"); im.thumbnail((240,165)); thumbs.append((im,r["sample_id"]))
        except OSError: pass
    if not thumbs: return
    cols=4; cw,ch=260,200; rows=(len(thumbs)+cols-1)//cols
    sheet=Image.new("RGB",(cols*cw,rows*ch),"#e9edf2"); draw=ImageDraw.Draw(sheet)
    for i,(im,label) in enumerate(thumbs):
        x=(i%cols)*cw+(cw-im.width)//2; y=(i//cols)*ch; sheet.paste(im,(x,y)); draw.text(((i%cols)*cw+8,y+170),label,fill="#202124")
    sheet.save(root/"preview.png")
