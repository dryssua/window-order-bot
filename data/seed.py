from app.db import get_connection, init_db

PRODUCT_TYPES = [
    # code, name, min_w, max_w, min_h, max_h, цена за м² в копейках
    ("window",       "Окно ПВХ",       400, 3000, 400, 2200, 18000),
    ("balcony_door", "Балконная дверь", 600, 1200, 1800, 2300, 22000),
    ("door",         "Входная дверь ПВХ", 700, 1100, 1900, 2200, 26000),
]

PROFILES = [
    ("profile_60", "Профиль 60 мм", 0),
    ("profile_70", "Профиль 70 мм", 12),
]

OPENING_TYPES = [
    ("fixed",     "Глухое",              0),
    ("turn",      "Поворотное",       3500),
    ("tilt_turn", "Поворотно-откидное", 5500),
]

COLORS = [
    ("white",      "Белый",       0),
    ("golden_oak", "Золотой дуб", 15),
    ("anthracite", "Антрацит",    20),
    ("brown",      "Коричневый",  15),
]


def seed() -> None:
    init_db()
    conn = get_connection()
    try:
        conn.executemany(
            "INSERT OR REPLACE INTO product_types VALUES (?,?,?,?,?,?,?)", PRODUCT_TYPES)
        conn.executemany(
            "INSERT OR REPLACE INTO profiles VALUES (?,?,?)", PROFILES)
        conn.executemany(
            "INSERT OR REPLACE INTO opening_types VALUES (?,?,?)", OPENING_TYPES)
        conn.executemany(
            "INSERT OR REPLACE INTO colors VALUES (?,?,?)", COLORS)
        conn.commit()
    finally:
        conn.close()
    print("Каталог загружен")


if __name__ == "__main__":
    seed()
