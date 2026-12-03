import re

_WORD_NUMBERS = {
    "десять": 10, "одиннадцать": 11, "двенадцать": 12, "тринадцать": 13,
    "четырнадцать": 14, "пятнадцать": 15, "шестнадцать": 16, "семнадцать": 17,
    "восемнадцать": 18, "девятнадцать": 19, "двадцать": 20, "тридцать": 30,
    "сорок": 40, "пятьдесят": 50, "шестьдесят": 60, "семьдесят": 70,
    "восемьдесят": 80, "девяносто": 90,
}
_UNITS = {"один": 1, "два": 2, "три": 3, "четыре": 4, "пять": 5, "шесть": 6, "семь": 7, "восемь": 8, "девять": 9}

_NUM_RE = "|".join(sorted(_WORD_NUMBERS, key=len, reverse=True))
_UNIT_RE = "|".join(_UNITS)

_HALF = re.compile(r"\bполтора\s+метра\b", re.IGNORECASE)
_METER_PLUS = re.compile(
    rf"\bметр\s+(?P<t>{_NUM_RE})(?:\s+(?P<u>{_UNIT_RE}))?\b", re.IGNORECASE
)
# одиночное "метр" (в "метр на метр"), но не "1 метр" и не "1,3 метра"
_METER = re.compile(r"(?<![\d,.])(?<!\d\s)\bметр\b", re.IGNORECASE)


def _meter_plus(m: re.Match) -> str:
    cm = _WORD_NUMBERS[m["t"].lower()] + _UNITS.get((m["u"] or "").lower(), 0)
    return f"{1000 + cm * 10} мм"


def normalize_text(text: str) -> str:
    text = _HALF.sub("1500 мм", text)
    text = _METER_PLUS.sub(_meter_plus, text)
    text = _METER.sub("1000 мм", text)
    return text
