"""Template compatibility, parameter enumeration and wording."""
from dataclasses import dataclass
from itertools import combinations, permutations
from .visibility import Ineligible, require

MATRIX = {"bar":{"vertical","horizontal","grouped","stacked"}, "line":{"categorical","seasonal","trend"},
          "pie":{"standard","exploded","doughnut"}, "table":{"mixed","numerical","financial","inventory"}}


@dataclass(frozen=True)
class Template:
    op: str
    category: str
    level: str
    types: tuple
    forms: tuple

    @property
    def id(self):
        return self.op + "_v1"

    def supports(self, v):
        if v.kind not in self.types or v.subtype not in MATRIX.get(v.kind, ()):
            return False
        if self.op == "stack":
            return v.subtype == "stacked"
        if v.subtype == "stacked":
            return False
        return True


REGISTRY = {}
def add(op, cat, level, types, *forms):
    REGISTRY[op] = Template(op, cat, level, tuple(types.split()), forms)


ALL = "bar line pie table"
NUM = "bar line table"
add("lookup","extraction","easy",NUM,"What value is shown for {a} in {s}?","For {s}, what is the displayed value at {a}?")
add("percent","extraction","easy","pie","What percentage is printed for {a}?","Read the displayed percentage for {a}.")
add("higher","comparison","easy",ALL,"For {s}, which is larger, {a} or {b}?","Which has the greater value in {s}: {a} or {b}?")
add("highest","comparison","medium",ALL,"Which category has the highest value in {s}?","For {s}, which category ranks first by value?")
add("lowest","comparison","medium",ALL,"Which category has the lowest value in {s}?","For {s}, which category ranks last by value?")
add("above","comparison","medium",NUM,"How many categories in {s} exceed {a}'s value?","In {s}, count the categories with values greater than the one for {a}.")
add("greater","comparison","easy",NUM,"In {s}, is {a} greater than {b}?","Does {a} have a higher value than {b} in {s}?")
add("stack","comparison","medium","bar","Which category has the tallest complete stack?","Which stacked bar reaches the highest total?")
add("sum","arithmetic","medium",NUM,"What is {a} plus {b} in {s}?","For {s}, what is the combined value of {a} and {b}?")
add("difference","arithmetic","medium",NUM,"In {s}, what is the absolute difference between {a} and {b}?","How far apart are the {s} values for {a} and {b}, in {unit}?")
add("total","arithmetic","medium",NUM,"What is the sum of all displayed values in {s}?","Add the displayed values across all categories for {s}.")
add("mean","arithmetic","medium",NUM,"What is the arithmetic mean of the displayed values in {s}?","Across the displayed categories, what is the average value in {s}?")
add("row_gap","arithmetic","hard","table","Sum the displayed columns in each row. What is the absolute difference between the totals for {a} and {b}?","How far apart are the totals for {a} and {b} after adding each row's numeric cells?")
add("ratio","ratios_percentages","hard",NUM,"For {s}, what is {a}'s value divided by {b}'s value?","In {s}, what is the ratio of {a} to {b}, expressed as a decimal?")
add("change","ratios_percentages","hard","line table bar","What is the signed percentage change in {s} from {a} to {b}?","Relative to {a}, by what percentage did {s} change at {b}?")
add("share","ratios_percentages","hard",NUM,"What percentage of the displayed total for {s} comes from {a}?","For {s}, express {a} as a percentage of the sum across categories.")
add("pie_gap","ratios_percentages","medium","pie","Using the printed percentages, how many percentage points separate {a} and {b}?","What is the absolute gap in percentage points between the labels for {a} and {b}?")
add("interval","trend","medium","line","Between which adjacent categories does {s} rise the most? Give the two labels in left-to-right order.","Identify the start and end labels of the largest upward step in {s}, in that order.")
add("falls","trend","medium","line","Moving left to right, how many adjacent steps in {s} go down?","Count the decreases between neighboring points in {s}.")
add("direction","trend","medium","line","How does {s} behave from left to right? {choices}","Classify the successive steps of {s}. {choices}")
add("joint","multi_step","hard",NUM,"For {s}, what percentage of the displayed total is contributed by {a} and {b} together?","Add {a} and {b} in {s}. What percentage of the sum across all categories is that?")
add("row_max","multi_step","hard","table bar","Which category has the greatest sum across the displayed series?","After adding the displayed series within each category, which category has the largest total?")
add("groups","multi_step","hard",NUM,"In {s}, subtract the combined value of {c} and {d} from the combined value of {a} and {b}.","For {s}, what is ({a} + {b}) minus ({c} + {d})?")
add("series_high","comparison","easy",NUM,"At {a}, which series has the highest value?","Compare the series at {a}. Which one is largest?")
add("drop","trend","medium","line","Between which adjacent categories does {s} drop the most? Give the start and end labels in order.","Identify the two ends of the largest downward step in {s}, from left to right.")
add("net","multi_step","hard","line","From the leftmost to the rightmost point, which series has the largest net increase?","Compare each series' final value minus its initial value. Which has the greatest positive change?")
add("top_share","multi_step","hard",NUM,"What percentage of the sum across {s} is contributed by its highest category?","For {s}, express the largest displayed value as a percentage of the displayed total.")
CHOICES = "Choose one: strictly increasing, strictly decreasing, constant, or mixed (all other patterns)."
ROUND = " Round to two decimal places, with exact halves rounded away from zero."
ROUNDED = {"mean","ratio","change","share","joint","top_share"}
TEMPORAL = {"Mon","Tue","Wed","Thu","Fri","Sat","Sun","Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec","January","February","March","April","June","July","August","September","October","November","December"}


def parameters(t, v):
    n = len(v.categories)
    for s in v.series:
        if t.op in {"stack","row_gap","row_max","net","series_high"} and s != v.series[0]:
            continue
        if t.op in {"lookup","percent","above","share","series_high"}:
            indices = ((i,) for i in range(n))
        elif t.op in {"sum","difference","joint","higher","row_gap","pie_gap"}:
            indices = combinations(range(n),2)
        elif t.op in {"greater","ratio"}:
            indices = permutations(range(n),2)
        elif t.op == "change":
            indices = ((i,i+1) for i in range(n-1))
        elif t.op == "groups":
            indices = combinations(range(n),4)
        else:
            indices = [()]
        for idx in indices:
            yield {"series":s,"categories":[v.categories[i] for i in idx]}


def evidence(t,v,p):
    require(t.supports(v), "incompatible subtype")
    s = p["series"]
    exact = s in v.exact
    op = t.op
    if op == "stack":
        return v.geometry[v.series[-1]], v.margin
    if op in {"row_gap","row_max"}:
        require(len(v.series)>1 and all(k in v.exact for k in v.series),"multiple exact series required")
    if op in {"net","series_high"}:
        require(len(v.series)>1,"multiple series required")
    if op in {"change"}:
        require(all(c in TEMPORAL or c.startswith("Week ") for c in v.categories), "chronological axis required")
    if op in {"sum","total","share","joint","groups","top_share"}:
        require(v.unit not in {"points","people","units"} or
                not any(c in TEMPORAL or c.startswith("Week ") for c in v.categories), "non-additive snapshots")
    if exact:
        return v.exact[s], 0
    require(op in {"higher","greater","highest","lowest","above","interval","drop","net","series_high","falls","direction"},
            "exact values hidden")
    return v.geometry[s], v.margin


def wording(t,v,p,variant):
    labels = {key:value for key,value in zip("abcd",p["categories"])}
    return t.forms[variant].format(s=p["series"],unit=v.unit,choices=CHOICES,**labels) + (ROUND if t.op in ROUNDED else "")

