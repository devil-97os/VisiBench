"""Conservative custom lookup grammar over renderer-verified table cells."""
import calendar
import re
from dataset_factory.qa.dataset import sources
from dataset_factory.qa.visibility import visible
from dataset_factory.qa.calibration import TEMPLATES,binding,check

def resolve(question, row, path, qa, rows):
    normalized=" ".join(question.casefold().split()).removesuffix("?").strip()
    matched=[r for r in rows if r["image_sha256"]==row["image_sha256"] and
             " ".join(r["question"].casefold().split()).removesuffix("?").strip()==normalized]
    if len(matched)==1:return matched[0]
    match=re.fullmatch(r"what is the value of (.+?) (?:in|on) (.+)",normalized)
    if not match or row["visual_type"]!="table":return None
    root=(qa.parent/"dataset").resolve()
    meta,img=sources(root)[row["image_id"]]
    if path!=img or meta["image_sha256"]!=row["image_sha256"]:raise ValueError("Table source identity changed")
    view=visible(meta,img)
    aliases={abbr.casefold():full.casefold() for abbr,full in zip(calendar.day_abbr,calendar.day_name)}
    candidates=[(series,cat) for series in view.series for cat in view.categories if series.casefold()==match[1]
                and match[2] in {cat.casefold(),aliases.get(cat.casefold())}]
    if len(candidates)!=1:return None
    series,cat=candidates[0]
    template=TEMPLATES["lookup"]
    params={"series":series,"categories":[cat]}
    answer=binding(template,view,params)
    check(template,view,params,answer)
    return dict(**answer,question=question,template_id=template.id,question_parameters=params)
