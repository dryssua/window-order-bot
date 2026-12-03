import re
import sqlite3
from dataclasses import dataclass

from app.schemas import OrderDraft

MAX_QUANTITY = 100
MAX_TILT_TURN_SASH_WIDTH_MM = 900   # демо-правило, не реальное

ASK = {
    "width_mm": "ширину (в мм или см)",
    "height_mm": "высоту (в мм или см)",
    "opening": "тип открывания (глухое, поворотное или поворотно-откидное)",
    "color": "цвет (белый, золотой дуб, антрацит, коричневый)",
}
FIELD_NAMES = {"width_mm": "ширину", "height_mm": "высоту"}

COLOR_STEMS = {
    "white": ("бел",),
    "golden_oak": ("золот", "дуб"),
    "anthracite": ("антрацит",),
    "brown": ("коричнев",),
}


def _name(conn, table: str, code: str) -> str:
    row = conn.execute(f"SELECT name FROM {table} WHERE code = ?", (code,)).fetchone()
    return row["name"].lower() if row else code


def _cross_check_text(draft: OrderDraft, conn, text: str) -> list[Issue]:
    t = text.lower()
    has_tilt_word = "откид" in t
    any_tilt = any(i.opening == "tilt_turn" for i in draft.items)
    issues = []
    for idx, item in enumerate(draft.items):
        n = idx + 1
        if item.opening in ("turn", "fixed") and has_tilt_word and not any_tilt:
            issues.append(Issue(idx, "opening", "check",
                f"Позиция {n}: в сообщении есть слово про откидывание, а я записал "
                f"«{_name(conn, 'opening_types', item.opening)}». Проверьте открывание."))
        if item.opening == "tilt_turn" and not has_tilt_word:
            issues.append(Issue(idx, "opening", "check",
                f"Позиция {n}: не нашёл в сообщении слова про откидывание, а я записал "
                f"«поворотно-откидное». Проверьте открывание."))
        if item.color and not any(s in t for s in COLOR_STEMS[item.color]):
            issues.append(Issue(idx, "color", "check",
                f"Позиция {n}: цвет «{_name(conn, 'colors', item.color)}» не найден "
                f"в вашем сообщении. Проверьте цвет."))
    return issues

@dataclass
class Issue:
    item_index: int     # -1 для проблем всего заказа
    field: str
    kind: str           # "missing" | "invalid" | "check"
    message: str


def blocking(issues: list[Issue]) -> list[Issue]:
    """Проблемы, без решения которых заказ оформлять нельзя."""
    return [i for i in issues if i.kind != "check"]


def _size_candidates(mm: int) -> set[str]:
    """Как клиент мог записать этот размер: в мм, в см или в метрах."""
    c = {str(mm)}
    if mm % 10 == 0:
        c.add(str(mm // 10))
    if mm % 1000 != 0:
        m = f"{mm / 1000:g}"                     # 1.3, 1.25
        c.update({m, m.replace(".", ",")})
    return c


def _size_mentioned(mm: int, text: str) -> bool:
    return any(
        re.search(rf"(?<![\d.,]){re.escape(c)}(?!\d)", text)
        for c in _size_candidates(mm)
    )



def validate_draft(
    draft: OrderDraft,
    conn: sqlite3.Connection,
    source_text: str | None = None,
) -> list[Issue]:
    if not draft.items:
        return [Issue(-1, "items", "missing",
                      "Не нашёл в сообщении, что именно вы хотите заказать. "
                      "Напишите тип изделия, размеры и количество.")]

    issues: list[Issue] = []

    for idx, item in enumerate(draft.items):
        n = idx + 1
        pt = conn.execute(
            "SELECT * FROM product_types WHERE code = ?", (item.product_type,)
        ).fetchone()

        # 1. Обязательные поля
        for field, ask in ASK.items():
            if getattr(item, field) is None:
                issues.append(Issue(idx, field, "missing", f"Позиция {n}: укажите {ask}."))

        # 2. Допустимые размеры (из таблицы product_types)
        if pt and item.width_mm is not None:
            if not pt["min_width_mm"] <= item.width_mm <= pt["max_width_mm"]:
                issues.append(Issue(idx, "width_mm", "invalid",
                    f"Позиция {n}: ширина должна быть от {pt['min_width_mm']} "
                    f"до {pt['max_width_mm']} мм."))
        if pt and item.height_mm is not None:
            if not pt["min_height_mm"] <= item.height_mm <= pt["max_height_mm"]:
                issues.append(Issue(idx, "height_mm", "invalid",
                    f"Позиция {n}: высота должна быть от {pt['min_height_mm']} "
                    f"до {pt['max_height_mm']} мм."))

        # 3. Совместимость параметров
        if item.product_type in ("door", "balcony_door") and item.opening == "fixed":
            issues.append(Issue(idx, "opening", "invalid",
                f"Позиция {n}: дверь не может быть глухой. Выберите поворотное "
                f"или поворотно-откидное открывание."))

        sashes = item.sashes or 1
        if (item.opening == "tilt_turn" and item.width_mm is not None
                and item.width_mm / sashes > MAX_TILT_TURN_SASH_WIDTH_MM):
            issues.append(Issue(idx, "sashes", "invalid",
                f"Позиция {n}: створка шире {MAX_TILT_TURN_SASH_WIDTH_MM} мм не "
                f"может быть поворотно-откидной. Добавьте створки или уменьшите ширину."))

        # 4. Количество
        if not 1 <= item.quantity <= MAX_QUANTITY:
            issues.append(Issue(idx, "quantity", "invalid",
                f"Позиция {n}: количество должно быть от 1 до {MAX_QUANTITY}."))

        # 5. Проверка "это число действительно есть в сообщении клиента"
        if source_text:
            for field, name in FIELD_NAMES.items():
                value = getattr(item, field)
                if value is not None and not _size_mentioned(int(round(value)), source_text):
                    issues.append(Issue(idx, field, "check",
                        f"Позиция {n}: {name} {int(round(value))} мм — не нашёл это "
                        f"число в вашем сообщении. Проверьте, пожалуйста."))
    if source_text:
        issues += _cross_check_text(draft, conn, source_text)
    return issues
