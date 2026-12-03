from aiogram.types import InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.pricing import calc_unit_price, format_byn
from app.schemas import OrderDraft

TEXT_FIELDS = {"width_mm", "height_mm", "quantity"}

PROMPTS = {
    "width_mm": "введите ширину в мм или см",
    "height_mm": "введите высоту в мм или см",
    "quantity": "введите количество (число)",
    "opening": "выберите тип открывания",
    "color": "выберите цвет",
    "sashes": "выберите количество створок",
}

EDITABLE = [("width_mm", "ширина"), ("height_mm", "высота"),
            ("opening", "открывание"), ("color", "цвет"), ("quantity", "кол-во")]


def load_names(conn) -> dict[str, dict[str, str]]:
    tables = ("product_types", "opening_types", "colors")
    return {
        t: {r["code"]: r["name"]
            for r in conn.execute(f"SELECT code, name FROM {t} ORDER BY rowid")}
        for t in tables
    }


def question_text(idx: int, field: str, reason: str | None = None) -> str:
    prompt = PROMPTS[field]
    if reason:
        return f"{reason}\n{prompt.capitalize()}."
    return f"Позиция {idx + 1}: {prompt}."


def question_keyboard(draft: OrderDraft, idx: int, field: str,
                      names: dict) -> InlineKeyboardMarkup | None:
    kb = InlineKeyboardBuilder()
    if field == "opening":
        for code, name in names["opening_types"].items():
            if code == "fixed" and draft.items[idx].product_type != "window":
                continue                      # двери не бывают глухими
            kb.button(text=name, callback_data=f"set:{idx}:opening:{code}")
        kb.adjust(1)
    elif field == "color":
        for code, name in names["colors"].items():
            kb.button(text=name, callback_data=f"set:{idx}:color:{code}")
        kb.adjust(2)
    elif field == "sashes":
        for n in (1, 2, 3, 4):
            kb.button(text=str(n), callback_data=f"set:{idx}:sashes:{n}")
        kb.adjust(4)
    else:
        return None
    return kb.as_markup()


def build_summary(draft: OrderDraft, issues, names: dict, conn) -> str:
    lines = ["Проверьте заказ:", ""]
    total = 0
    for n, it in enumerate(draft.items, 1):
        unit = calc_unit_price(it, conn)
        line_total = unit * it.quantity
        total += line_total
        sashes = f", створок: {it.sashes}" if it.sashes else ""
        lines.append(
            f"{n}. {names['product_types'][it.product_type]} "
            f"{int(round(it.width_mm))}×{int(round(it.height_mm))} мм{sashes}\n"
            f"   {names['opening_types'][it.opening]}, {names['colors'][it.color].lower()}\n"
            f"   {it.quantity} шт. × {format_byn(unit)} = {format_byn(line_total)} BYN"
        )
    lines += ["", f"Итого: {format_byn(total)} BYN"]
    if draft.delivery_address:
        lines.append(f"Адрес: {draft.delivery_address}")
    if draft.delivery_date:
        lines.append(f"Дата доставки: {draft.delivery_date}")

    warnings = [i.message for i in issues if i.kind == "check"]
    if warnings:
        lines += ["", "Обратите внимание:"] + [f"⚠️ {w}" for w in warnings]
    lines += ["", "Цена предварительная, окончательную подтвердит менеджер."]
    return "\n".join(lines)


def confirm_keyboard() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="✅ Подтвердить", callback_data="confirm")
    kb.button(text="✏️ Изменить", callback_data="edit")
    kb.button(text="❌ Отмена", callback_data="cancel")
    kb.adjust(1, 2)
    return kb.as_markup()


def edit_keyboard(draft: OrderDraft) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for idx in range(len(draft.items)):
        for field, label in EDITABLE:
            kb.button(text=f"Поз. {idx + 1}: {label}", callback_data=f"edit:{idx}:{field}")
    kb.button(text="⬅️ Назад", callback_data="back")
    kb.adjust(2)
    return kb.as_markup()

NO_PHONE = "Без телефона"

def phone_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📱 Поделиться номером", request_contact=True)],
            [KeyboardButton(text=NO_PHONE)],
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
    )
