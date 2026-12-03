from app.db import get_connection

conn = get_connection()

for table in ["product_types", "profiles", "opening_types", "colors"]:
    print(f"\n== {table} ==")
    for row in conn.execute(f"SELECT * FROM {table}"):
        print(dict(row))

conn.close()
