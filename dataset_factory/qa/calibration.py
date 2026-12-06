"""Versioned question tiers. Operation counts refer to arithmetic or visual reasoning steps."""
from dataclasses import dataclass, replace
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction
from .templates import REGISTRY, Template, parameters, wording
from .answers import compute
from .reference import verify_reference
from .visibility import require

PRESETS={"balanced":(35,45,20),"beginner":(60,35,5),"advanced":(20,40,40)}
@dataclass(frozen=True)
class Calibrated(Template):
    @property
    def id(self):
        return self.op+"_v2"

LEVELS={
 "easy":"lookup percent highest lowest higher greater series_high stack",
 "medium":"sum difference pie_gap falls above direction ratio",
 "hard":"groups row_gap net change pair_share",
}
STEPS={"lookup":0,"percent":0,"above":2,"falls":2,"direction":2,"groups":3,"row_gap":3,"net":3,"change":3,"pair_share":3}
TEMPLATES={}
for level,ops in LEVELS.items():
    for op in ops.split():
        if op=="pair_share":
            t=Calibrated(op,"ratios_percentages",level,("bar","line","table","pie"),
                        ("Of {a} and {b} combined in {s}, what percentage comes from {b}? Give the nearest whole percent (round halves up).",))
        else:
            old=REGISTRY[op]
            t=Calibrated(op,old.category,level,old.types,old.forms)
        TEMPLATES[op]=t


def choices(t,v):
    return parameters(replace(t,op="sum") if t.op=="pair_share" else t,v)


def binding(t,v,p):
    require(t==TEMPLATES[t.op] and t.supports(v),"invalid calibrated difficulty or subtype")
    op=t.op
    if op in {"row_gap","net"}: require(len(v.series)==2,"limit cross-series work to two series")
    if op in {"falls","above","direction"}: require(len(v.categories)<=5,"too many adjacent comparisons")
    if op=="pair_share":
        require(p["series"] in v.exact,"exact values hidden")
        a,b=[v.exact[p["series"]][v.categories.index(c)] for c in p["categories"]]
        require(a>0 and b>0 and max(a,b)<=2500,"invalid or excessive percentage operands")
        value=int((100*b/(a+b)).quantize(Decimal(1),rounding=ROUND_HALF_UP))
        return dict(answer=value,display_answer=str(value),answer_type="integer",answer_unit="%",
                    rounding_precision=0,numerical_tolerance=0,tolerance_policy="absolute")
    a=compute(t,v,p)
    if op in {"ratio","change"}:
        require(Decimal(a["display_answer"])*10==(Decimal(a["display_answer"])*10).to_integral_value(),"unnecessary hundredths")
    if op in {"groups","sum","difference","row_gap","change","ratio"}:
        cols=v.exact.values() if op=="row_gap" else [v.exact[p["series"]]]
        require(all(abs(col[v.categories.index(c)])<=2500 for col in cols for c in p["categories"]),"large arithmetic operand")
    return a


def check(t,v,p,a):
    if t.op=="pair_share":
        vals=dict(zip(v.categories,map(Fraction,v.exact[p["series"]])))
        x,y=map(vals.__getitem__,p["categories"])
        require(x>0 and y>0,"undefined percentage")
        # Half-up from integer quotient and remainder, independent of Decimal calculation.
        n,d=(100/(1+x/y)).as_integer_ratio()
        expected=n//d+int(2*(n%d)>=d)
        require(type(a["answer"]) is int and a["answer"]==expected and a["answer_unit"]=="%" and
                a["rounding_precision"]==0,"percentage reference mismatch")
    else:
        verify_reference(t,v,p,a)


def phrase(t,v,p,variant):
    text=wording(t,v,p,variant)
    if t.op=="pair_share" and v.kind=="pie": text="Use the printed percentages. "+text
    if t.op in {"lookup","sum","difference","groups","row_gap"} and v.unit not in text:
        text+=f" Give your answer in {v.unit}."
    return text



def submission_phrase(t,v,p,variant):
    cats=p["categories"]
    if t.op=="pie_gap":
        return f"How many percentage points apart are the printed shares for {cats[0]} and {cats[1]}?"
    if t.op=="falls":
        return f"How many times does {p['series']} decrease from one point to the next?"
    if t.op=="groups":
        a,b,c,d=cats
        return f"For {p['series']}, add {a} and {b}, then subtract the total for {c} and {d}. What is the result in {v.unit}?"
    return phrase(t,v,p,variant)
