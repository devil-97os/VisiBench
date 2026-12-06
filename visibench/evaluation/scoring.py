"""Deterministic, CPU-only answer parsing and scoring. Parsing never sees the key."""
import json
import re
import unicodedata
from dataclasses import asdict, dataclass
from fractions import Fraction
from math import gcd

VERSION = "1.0.2"
NUMBER = r"[+-]?(?:(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?"
UNITS = {
    "%": ("percent", "percentage", "per cent"),
    "percentage points": ("percentage point", "pp", "p.p"),
    "usd": ("$", "dollar", "dollars", "us dollars"),
    "eur": ("€", "euro", "euros"), "gbp": ("£", "pounds sterling"),
    "usd thousands": ("thousand usd", "thousand dollars", "thousands of dollars"),
    "kg": ("kilogram", "kilograms"), "g": ("gram", "grams"),
    "kwh": ("kilowatt-hours",), "wh": ("watt-hours",),
    "mm": ("millimeters", "millimetres"), "cm": ("centimeters", "centimetres"),
}
CONVERSIONS = {("g","kg"): Fraction(1,1000), ("wh","kwh"): Fraction(1,1000),
               ("cm","mm"): Fraction(10), ("usd","usd thousands"): Fraction(1,1000)}
CONVERSIONS.update({(b,a): 1/factor for (a,b),factor in list(CONVERSIONS.items())})
NUMERIC = {"integer", "decimal", "numeric", "ratio"}
DIRECTION = ["strictly increasing", "strictly decreasing", "constant", "mixed"]
FINAL = re.compile(r"(?:^|(?<=[\s.;]))(?:the\s+)?(?:final\s+answer(?:\s+is)?\s*[:=]?|answer\s+(?:is|equals)\b\s*[:=]?|answer\s*[:=])\s*", re.I)
REFUSAL = re.compile(r"\b(?:cannot|can't|unable to|can’t|do not know|don't know|not enough information|insufficient information|i refuse|i decline)\b", re.I)


def normalize(text):
    return " ".join(unicodedata.normalize("NFKC", str(text)).casefold().strip(" \t\r\n.,!?;:\"'“”‘’()").split())


def unit_name(value):
    unit = normalize(value or "")
    for name, aliases in UNITS.items():
        if unit == name or unit in aliases:
            return name
    if unit in {"", "units", "steps", "categories", "tickets", "points", "views", "visits",
                "tonnes", "meals", "orders", "passengers", "items", "people", "ratio"}:
        return unit
    # Unregistered units can contain case-sensitive SI prefixes, e.g. mWh vs MWh.
    return " ".join(str(value).strip().split())


def quantity(token):
    token = token.replace(",", "")
    exponent = re.search(r"[eE]([+-]?\d+)$", token)
    if len(token) > 100 or (exponent and abs(int(exponent[1])) > 100):
        raise ValueError("numeric literal exceeds parser limits")
    return Fraction(token)


@dataclass(frozen=True)
class Parsed:
    status: str
    value: object = None
    unit: str = ""
    form: str = ""
    reason: str = ""


def numeric(text):
    # The whole candidate must be one quantity, optionally with a unit.
    pattern = (rf"(?P<sign>[+-]?)(?P<currency>[$€£]|USD|GBP|EUR)\s*"
               rf"(?P<amount>{NUMBER})|(?P<plain>{NUMBER})")
    match = re.fullmatch(rf"(?:{pattern})(?:\s*(?P<op>[:/])\s*(?P<den>{NUMBER}))?"
                         r"(?:\s*(?P<unit>%|[^\W\d_]+(?:[\s.-]+[^\W\d_]+)*))?", text, re.I)
    if not match:
        status = "ambiguous" if len(re.findall(NUMBER, text)) > 1 else "unparseable"
        return Parsed(status, reason="multiple unresolved numbers" if status=="ambiguous" else "expected one quantity")
    sign, prefix, suffix = match["sign"], match["currency"], match["unit"]
    if (sign and match["amount"].startswith(("+","-"))) or (prefix and suffix and unit_name(prefix)!=unit_name(suffix)):
        return Parsed("unparseable", reason="conflicting signs or units")
    try:
        value = quantity(match["plain"] or (sign + match["amount"]))
        form = "decimal"
        if match["op"]:
            den = quantity(match["den"])
            if not den:
                return Parsed("unparseable", reason="zero denominator")
            form = "fraction" if match["op"]=="/" else "ratio"
            if form=="ratio" and value.denominator==den.denominator==1 and den>0 and gcd(value.numerator,den.numerator)==1:
                form = "simplified_ratio"
            value /= den
    except ValueError as exc:
        return Parsed("unparseable", reason=str(exc))
    return Parsed("parsed", str(value), unit_name(prefix or suffix), form)


def parse(raw, kind, choices=()):
    if raw is None or not str(raw).strip():
        return Parsed("empty", reason="empty response")
    text = unicodedata.normalize("NFKC", str(raw)).replace("−","-").replace("**","").strip(" \n\t\r`")
    markers = list(FINAL.finditer(text))
    if markers:
        # An explicit final answer takes precedence over working. Conflicting final declarations are ambiguous.
        finals = [m for m in markers if "final" in m[0].lower()]
        active = finals or markers
        if len(active)>1:
            return Parsed("ambiguous", reason="multiple answer declarations")
        text = text[active[0].end():].strip()
    if REFUSAL.search(text):
        return Parsed("refusal", reason="model declined to answer")
    text = text.strip().rstrip(".!").strip()
    if not text:
        return Parsed("unparseable", reason="no answer after formatting")
    if kind in NUMERIC:
        return numeric(text)
    if re.search(r"\s+(?:or|versus)\s+", text, re.I):
        return Parsed("ambiguous", reason="multiple alternatives")
    key = normalize(text)
    if kind=="boolean":
        if re.search(r"\b(?:yes|true)\b",key) and re.search(r"\b(?:no|false)\b",key):
            return Parsed("ambiguous", reason="conflicting boolean values")
        if key not in {"true","false","yes","no"}:
            return Parsed("unparseable", reason="expected yes/no or true/false")
        return Parsed("parsed", key in {"true","yes"})
    if kind=="multiple_choice":
        choices = [normalize(x) for x in choices]
        letter = re.fullmatch(r"\(?([a-z])\)?[.)]?",key)
        if choices and letter and ord(letter[1])-97 < len(choices):
            key = choices[ord(letter[1])-97]
        if choices and key not in choices:
            return Parsed("unparseable", reason="response is outside the listed choices")
    if kind=="sequence":
        if text.startswith("["):
            try:
                seq = json.loads(text)
            except ValueError:
                seq = None
            if not isinstance(seq,list) or not all(isinstance(x,str) for x in seq):
                return Parsed("unparseable", reason="invalid sequence")
        else:
            seq = re.split(r"\s*(?:→|->|,|\s+to\s+)\s*",text,flags=re.I)
        if len(seq)<2 or not all(normalize(x) for x in seq):
            return Parsed("unparseable", reason="expected ordered labels")
        return Parsed("parsed", [normalize(x) for x in seq])
    if kind not in {"categorical","multiple_choice"}:
        raise ValueError(f"unsupported answer type {kind}")
    return Parsed("parsed", key)


def score(row, raw, error=None, error_type=None):
    kind = row["answer_type"]
    choices = row.get("choices", DIRECTION if row.get("template_id")=="direction_v1" else ())
    parsed = (Parsed("timeout" if error_type=="timeout" else "inference_failure",reason=str(error))
              if error is not None else parse(raw,kind,choices))
    tolerance = row.get("numerical_tolerance")
    policy = row.get("tolerance_policy") or "absolute"
    result = dict(parsed_answer=asdict(parsed),status=parsed.status,correct=False,reason=parsed.reason,
                  applied_tolerance=tolerance,tolerance_policy=policy if kind in NUMERIC else None,
                  rounding_precision=row.get("rounding_precision"))
    if parsed.status!="parsed":
        return result
    truth = row["answer"]
    reason = "answer differs"
    if kind in NUMERIC:
        actual = Fraction(parsed.value)
        if kind=="ratio" and ":" in str(truth):
            parts=str(truth).split(":")
            if len(parts)!=2 or not Fraction(parts[1]):
                raise ValueError("invalid ratio key")
            expected=Fraction(parts[0])/Fraction(parts[1])
        else:
            expected=Fraction(str(truth))
        unit = unit_name(row.get("answer_unit"))
        factor = 1 if not parsed.unit or parsed.unit==unit else CONVERSIONS.get((parsed.unit,unit))
        precision = row.get("rounding_precision")
        tol = Fraction(str(tolerance or 0))
        if tol<0 or policy not in {"absolute","relative"}:
            raise ValueError("invalid declared tolerance")
        required = row.get("ratio_format") or ("decimal" if unit=="ratio" and precision is not None else None)
        if factor is None:
            correct,reason=False,"incompatible explicit unit"
        elif required and parsed.form!=required and not (required=="ratio" and parsed.form=="simplified_ratio"):
            correct,reason=False,"requested ratio format differs"
        elif precision is not None and ((actual*factor)*10**precision).denominator!=1:
            correct,reason=False,"answer exceeds requested decimal precision"
        else:
            correct = abs(actual*factor-expected) <= (tol*abs(expected) if policy=="relative" else tol)
            reason = "outside declared tolerance"
    elif kind=="multiple_choice" and choices:
        key=parse(str(truth),kind,choices)
        if key.status!="parsed":
            raise ValueError("ground truth is outside the declared choices")
        correct=parsed.value==key.value
    elif kind=="boolean":
        correct = parsed.value is truth
    elif kind=="sequence":
        correct = parsed.value==[normalize(x) for x in truth]
    else:
        correct = parsed.value in {normalize(x) for x in [truth,*row.get("answer_aliases",[])]}
    result.update(status="correct" if correct else "incorrect",correct=correct,
                  reason="matched under declared answer policy" if correct else reason)
    return result

