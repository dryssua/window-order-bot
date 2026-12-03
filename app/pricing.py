import sqlite3

from app.schemas import WindowItem

DEFAULT_PROFILE = "profile_60"


def calc_unit_price(item: WindowItem, conn: sqlite3.Connection,
                    profile: str = DEFAULT_PROFILE) -> int:
    """Цена одной штуки в копейках."""
    required = (item.width_mm, item.height_mm, item.opening, item.color)
    if any(v is None for v in required):
        raise ValueError("Недостаточно данных для расчёта цены")

    pt = conn.execute("SELECT * FROM product_types WHERE code = ?",
                      (item.product_type,)).fetchone()
    prof = conn.execute("SELECT * FROM profiles WHERE code = ?", (profile,)).fetchone()
    color = conn.execute("SELECT * FROM colors WHERE code = ?", (item.color,)).fetchone()
    opening = conn.execute("SELECT * FROM opening_types WHERE code = ?",
                           (item.opening,)).fetchone()

    width, height = int(round(item.width_mm)), int(round(item.height_mm))

    base = width * height * pt["base_price_per_m2"] // 1_000_000      # цена по площади
    markup = prof["markup_percent"] + color["markup_percent"]
    price = base * (100 + markup) // 100

    # демо-упрощение: наценка за каждую створку, если открывание не "глухое"
    if item.opening != "fixed":
        price += opening["surcharge_per_sash"] * (item.sashes or 1)

    return price


def calc_total(items: list[WindowItem], conn: sqlite3.Connection) -> int:
    return sum(calc_unit_price(i, conn) * i.quantity for i in items)


def format_byn(kopecks: int) -> str:
    return f"{kopecks // 100}.{kopecks % 100:02d}"
