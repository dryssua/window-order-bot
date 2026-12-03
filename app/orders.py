import sqlite3

from app.pricing import calc_unit_price
from app.schemas import OrderDraft


def get_customer_phone(conn: sqlite3.Connection, telegram_id: int) -> str | None:
    row = conn.execute(
        "SELECT phone FROM customers WHERE telegram_id = ?", (telegram_id,)
    ).fetchone()
    return row["phone"] if row else None


def save_order(
    conn: sqlite3.Connection,
    *,
    telegram_id: int,
    name: str | None,
    phone: str | None,
    draft: OrderDraft,
    raw_text: str | None,
) -> tuple[int, int]:
    """Сохраняет клиента, заказ и позиции. Возвращает (номер заказа, сумма в копейках)."""
    # Цены считаем до любых записей: если данных не хватает, в БД не попадёт ничего.
    prices = [calc_unit_price(item, conn) for item in draft.items]
    total = sum(p * item.quantity for p, item in zip(prices, draft.items))

    with conn:  # транзакция: commit при успехе, rollback при любой ошибке
        conn.execute(
            """
            INSERT INTO customers (telegram_id, name, phone) VALUES (?, ?, ?)
            ON CONFLICT(telegram_id) DO UPDATE SET
                name  = excluded.name,
                phone = COALESCE(excluded.phone, customers.phone)
            """,
            (telegram_id, name, phone),
        )
        customer_id = conn.execute(
            "SELECT id FROM customers WHERE telegram_id = ?", (telegram_id,)
        ).fetchone()["id"]

        cur = conn.execute(
            """
            INSERT INTO orders
                (customer_id, delivery_address, delivery_date, total_price, raw_text)
            VALUES (?, ?, ?, ?, ?)
            """,
            (customer_id, draft.delivery_address, draft.delivery_date, total, raw_text),
        )
        order_id = cur.lastrowid

        conn.executemany(
            """
            INSERT INTO order_items
                (order_id, product_type, width_mm, height_mm, sashes, opening,
                 profile, color, quantity, unit_price)
            VALUES (?, ?, ?, ?, ?, ?, 'profile_60', ?, ?, ?)
            """,
            [
                (order_id, i.product_type, int(round(i.width_mm)), int(round(i.height_mm)),
                 i.sashes or 1, i.opening, i.color, i.quantity, price)
                for i, price in zip(draft.items, prices)
            ],
        )
    return order_id, total
