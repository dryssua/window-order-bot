import re
from typing import get_args

from app.schemas import ColorCode, OpeningType, OrderDraft, to_mm
from app.text_normalizer import normalize_text

NUMBER_RE = re.compile(r"\d+(?:[.,]\d+)?")


def parse_number(text: str) -> float | None:
    m = NUMBER_RE.search(normalize_text(text))
    return float(m.group().replace(",", ".")) if m else None


def apply_value(draft: OrderDraft, idx: int, field: str, raw: str) -> bool:
    """Записывает ответ клиента в заявку. False, если значение не подошло."""
    if not 0 <= idx < len(draft.items):
        return False
    item = draft.items[idx]

    if field in ("width_mm", "height_mm"):
        number = parse_number(raw)
        if number is None or number <= 0:
            return False
        setattr(item, field, to_mm(number))
    elif field == "quantity":
        number = parse_number(raw)
        if number is None or number < 1:
            return False
        item.quantity = int(number)
    elif field == "sashes":
        if not raw.isdigit() or not 1 <= int(raw) <= 6:
            return False
        item.sashes = int(raw)
    elif field == "opening":
        if raw not in get_args(OpeningType):
            return False
        item.opening = raw
    elif field == "color":
        if raw not in get_args(ColorCode):
            return False
        item.color = raw
    else:
        return False
    return True
