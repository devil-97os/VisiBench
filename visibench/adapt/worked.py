"""Construct worked targets from rendered exact values and check using rational arithmetic."""
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction

def solution(row,view):
    a,b=row["question_parameters"]["categories"]
    series=row["question_parameters"]["series"]
    col=view.exact[series]
    x,y=[Decimal(col[view.categories.index(k)]) for k in (a,b)]
    op=row["template_id"]
    u,v=Fraction(x),Fraction(y)
    if op=="sum_v2":
        result=x+y
        valid=Fraction(result)==u+v
        calculation=f"{x} + {y} = {result}."
    elif op=="difference_v2":
        high,low=max(x,y),min(x,y)
        result=high-low
        valid=Fraction(result)==abs(v-u)
        calculation=f"{high} - {low} = {result}."
    elif op=="pair_share_v2" and min(x,y)>0:
        total=x+y
        result=(100*y/total).quantize(Decimal(1),rounding=ROUND_HALF_UP)
        ratio=100*v/(u+v)
        valid=Fraction(total)==u+v and int(result)==(2*ratio.numerator+ratio.denominator)//(2*ratio.denominator)
        calculation=f"Combined: {x} + {y} = {total}. Share: 100 × {y} / {total}, rounded to {result}%."
    else: raise ValueError("Unsupported worked operation")
    if not valid or Fraction(result)!=Fraction(str(row["answer"])): raise ValueError("Worked answer mismatch")
    return f"{series}: {a} = {x}, {b} = {y}. {calculation} Final answer: {row['display_answer']}."

