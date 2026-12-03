import pytest

from app.orders import get_customer_phone, save_order
from app.pricing import calc_total
from app.schemas import OrderDraft


def test_save_order(conn, make_item):
    draft = OrderDraft(
        items=[make_item(quantity=2), make_item(sashes=None, opening="turn")],
        delivery_address="Могилёв",
    )
    order_id, total = save_order(conn, telegram_id=1, name="Тест",
                                 phone="+375291234567", draft=draft, raw_text="текст")

    assert total == calc_total(draft.items, conn)
    order = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    assert order["status"] == "new"
    assert order["total_price"] == total
    assert order["raw_text"] == "текст"
    assert order["delivery_address"] == "Могилёв"

    items = conn.execute(
        "SELECT * FROM order_items WHERE order_id = ? ORDER BY id", (order_id,)).fetchall()
    assert len(items) == 2
    assert items[0]["width_mm"] == 1200
    assert items[1]["sashes"] == 1          # None превращается в 1


def test_customer_reused_and_phone_kept(conn, make_item):
    draft = OrderDraft(items=[make_item()])
    save_order(conn, telegram_id=7, name="А", phone="+375291111111",
               draft=draft, raw_text=None)
    save_order(conn, telegram_id=7, name="А", phone=None, draft=draft, raw_text=None)

    assert conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0] == 2
    assert get_customer_phone(conn, 7) == "+375291111111"


def test_nothing_saved_on_error(conn, make_item):
    draft = OrderDraft(items=[make_item(color=None)])     # цену не посчитать
    with pytest.raises(ValueError):
        save_order(conn, telegram_id=5, name="Б", phone=None, draft=draft, raw_text=None)
    assert conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0] == 0


def test_unknown_customer_has_no_phone(conn):
    assert get_customer_phone(conn, 999) is None
