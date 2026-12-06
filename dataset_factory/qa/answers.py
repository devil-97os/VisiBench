"""Exact ground truth and ambiguity checks."""
from decimal import Decimal as D, ROUND_HALF_UP
from .templates import ROUNDED, evidence
from .visibility import require


def compute(t, view, p):
    values, margin = evidence(t,view,p)
    idx = [view.categories.index(c) for c in p["categories"]]
    v = [D(str(x)) for x in values]
    op, cats = t.op, view.categories
    selected = [v[i] for i in idx]
    unit = view.unit
    kind = "numeric"
    if op in {"lookup","percent"}:
        result = selected[0]
    elif op in {"series_high","net"}:
        source = view.exact if not margin else view.geometry
        scores = {name:(col[-1]-col[0] if op=="net" else col[idx[0]]) for name,col in source.items()}
        best, runner = sorted(scores.values(),reverse=True)[:2]
        require(best-runner > margin*(2 if op=="net" else 1),"tied or visually close series")
        require(op!="net" or best>margin,"no clear net increase")
        result,kind=max(scores,key=scores.get),"categorical"
    elif op in {"highest","lowest","stack","row_max","interval","drop"}:
        rank = v
        if op == "row_max":
            rank = list(map(sum,zip(*view.exact.values())))
        if op in {"interval","drop"}:
            rank = [b-a for a,b in zip(v,v[1:])]
        if op in {"lowest","drop"}:
            rank = [-x for x in rank]
        best, runner = sorted(rank,reverse=True)[:2]
        require(best-runner > margin*(2 if op in {"interval","drop"} else 1),"tied or visually close extrema")
        i = rank.index(best)
        if op in {"interval","drop"}:
            require(best > margin,"no clear interval in requested direction")
            result, kind = list(cats[i:i+2]), "sequence"
        else:
            result, kind = cats[i],"categorical"
    elif op in {"higher","greater"}:
        a,b = selected
        require(abs(a-b)>margin,"tied or visually close pair")
        if op=="higher":
            result, kind = p["categories"][int(b>a)], "categorical"
        else:
            result, kind = a>b,"boolean"
    elif op=="above":
        require(not margin or all(abs(x-selected[0])>margin for i,x in enumerate(v) if i!=idx[0]),"unclear threshold crossing")
        result,unit = D(sum(x>selected[0] for x in v)), "categories"
    elif op in {"sum","total","difference","mean","groups","row_gap","pie_gap"}:
        if op=="sum": result=sum(selected)
        elif op=="total": result=sum(v)
        elif op=="mean": result=sum(v)/len(v)
        elif op=="groups": result=sum(selected[:2])-sum(selected[2:])
        elif op=="row_gap": result=abs(sum(col[idx[0]]-col[idx[1]] for col in view.exact.values()))
        else: result=abs(selected[0]-selected[1])
        if op=="pie_gap": unit="percentage points"
    elif op in {"ratio","change","joint","share","top_share"}:
        if op=="ratio":
            require(selected[1]!=0,"zero denominator")
            result,unit=selected[0]/selected[1], "ratio"
        elif op=="change":
            require(selected[0]>0,"nonpositive baseline")
            result,unit=100*(selected[1]-selected[0])/selected[0], "%"
        else:
            require(min(v)>=0 and sum(v)>0,"undefined contribution")
            if op=="top_share":
                require(v.count(max(v))==1,"tied maximum")
            result,unit=100*(max(v) if op=="top_share" else sum(selected))/sum(v), "%"
    else:
        differences=[b-a for a,b in zip(v,v[1:])]
        require(not margin or all(abs(d)>margin for d in differences),"unclear adjacent steps")
        if op=="falls":
            result,unit=D(sum(d<0 for d in differences)), "steps"
        elif op=="direction":
            result = ("strictly increasing" if min(differences)>0 else "strictly decreasing" if
                      max(differences)<0 else "constant" if all(d==0 for d in differences) else "mixed")
            kind="multiple_choice"
        else: raise KeyError(op)
    precision = 2 if op in ROUNDED else None
    if kind=="numeric":
        if precision is not None:
            result = result.quantize(D(".01"),rounding=ROUND_HALF_UP)
        if not result: result=abs(result)
        display=format(result,"f")
        kind="integer" if precision is None and result==result.to_integral_value() else "decimal"
        canonical=int(result) if kind=="integer" else display
    else:
        unit=None
        canonical=result
        display=" → ".join(result) if isinstance(result,list) else str(result).lower() if isinstance(result,bool) else result
    return dict(answer=canonical,display_answer=display,answer_type=kind,answer_unit=unit,
                rounding_precision=precision,numerical_tolerance=0 if kind in {"integer","decimal"} else None,
                tolerance_policy="absolute" if kind in {"integer","decimal"} else None)

