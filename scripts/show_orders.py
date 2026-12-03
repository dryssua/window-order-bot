from app.db import get_connection
from app.pricing import format_byn

conn = get_connection()
rows = conn.execute("""
    SELECT o.id, o.created_at, c.name, c.phone, o.status, o.total_price,
           COUNT(i.id) AS positions, SUM(i.quantity) AS pieces
    FROM orders o
    JOIN customers c   ON c.id = o.customer_id
    JOIN order_items i ON i.order_id = o.id
    GROUP BY o.id
    ORDER BY o.id DESC
    LIMIT 20
""").fetchall()

for r in rows:
    print(f"№{r['id']}  {r['created_at']}  {r['name']}  {r['phone'] or '-'}  "
          f"{r['status']}  позиций: {r['positions']}, шт.: {r['pieces']}  "
          f"{format_byn(r['total_price'])} BYN")
conn.close()
