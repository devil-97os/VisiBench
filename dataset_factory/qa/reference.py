"""Independent rational-arithmetic oracle for a bound instance."""
from fractions import Fraction as F
from .templates import ROUNDED
from .visibility import require


def verify_reference(t,v,p,answer):
    op=t.op
    name=v.series[-1] if op=="stack" else p["series"]
    source=v.exact if name in v.exact and op!="stack" else v.geometry
    data=dict(zip(v.categories,(F(str(x)) for x in source[name])))
    keys=p["categories"]
    chosen=[data[k] for k in keys]
    seq=list(data.values())
    steps=[seq[i]-seq[i-1] for i in range(1,len(seq))]
    rows={k:sum(F(str(col[i])) for col in v.exact.values()) for i,k in enumerate(v.categories)}
    if op in {"lookup","percent"}: expected=chosen[0]
    elif op=="higher": expected=max(keys,key=data.get)
    elif op=="greater": expected=chosen[0]>chosen[1]
    elif op in {"highest","stack"}: expected=max(data,key=data.get)
    elif op=="lowest": expected=min(data,key=data.get)
    elif op=="above": expected=len([x for x in seq if x>chosen[0]])
    elif op=="row_max": expected=max(rows,key=rows.get)
    elif op=="row_gap": expected=max(rows[k] for k in keys)-min(rows[k] for k in keys)
    elif op=="sum": expected=sum(chosen)
    elif op in {"difference","pie_gap"}: expected=max(chosen)-min(chosen)
    elif op=="total": expected=sum(seq)
    elif op=="mean": expected=sum(x/len(seq) for x in seq)
    elif op=="groups": expected=chosen[0]-chosen[2]+chosen[1]-chosen[3]
    elif op=="ratio": expected=chosen[0]/chosen[1]
    elif op=="change": expected=(chosen[1]/chosen[0]-1)*100
    elif op in {"share","joint"}: expected=sum(100*x/sum(seq) for x in chosen)
    elif op=="top_share": expected=100*max(seq)/sum(seq)
    elif op in {"series_high","net"}:
        scores=[]
        for series in v.series:
            col=[F(str(x)) for x in source[series]]
            scores.append(col[-1]-col[0] if op=="net" else col[v.categories.index(keys[0])])
        expected=v.series[scores.index(max(scores))]
    elif op in {"interval","drop"}:
        j=steps.index(max(steps) if op=="interval" else min(steps))
        expected=list(v.categories[j:j+2])
    elif op=="falls": expected=len([x for x in steps if x<0])
    elif op=="direction":
        signs={0 if x==0 else 1 if x>0 else -1 for x in steps}
        expected=({(1,):"strictly increasing",(-1,):"strictly decreasing",(0,):"constant"}
                  .get(tuple(sorted(signs)),"mixed"))
    else: raise KeyError(op)
    if op in ROUNDED:
        scaled=abs(expected)*100
        rounded=(2*scaled.numerator+scaled.denominator)//(2*scaled.denominator)
        expected=F(rounded if expected>=0 else -rounded,100)
    value=answer["answer"]
    if answer["answer_type"] in {"integer","decimal"}:
        require(type(value) in {int,str} and F(str(value))==expected,"reference numerical mismatch")
    else:
        require(type(value)==type(expected) and value==expected,"reference logical mismatch")

