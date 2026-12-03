PRAGMA foreign_keys = ON;

-- Справочники ------------------------------------------------

CREATE TABLE IF NOT EXISTS product_types (
    code              TEXT PRIMARY KEY,      -- window, balcony_door, door
    name              TEXT NOT NULL,
    min_width_mm      INTEGER NOT NULL,
    max_width_mm      INTEGER NOT NULL,
    min_height_mm     INTEGER NOT NULL,
    max_height_mm     INTEGER NOT NULL,
    base_price_per_m2 INTEGER NOT NULL       -- копейки за м²
);

CREATE TABLE IF NOT EXISTS profiles (
    code           TEXT PRIMARY KEY,
    name           TEXT NOT NULL,
    markup_percent INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS opening_types (
    code              TEXT PRIMARY KEY,      -- fixed, turn, tilt_turn
    name              TEXT NOT NULL,
    surcharge_per_sash INTEGER NOT NULL DEFAULT 0   -- копейки за открывающуюся створку
);

CREATE TABLE IF NOT EXISTS colors (
    code           TEXT PRIMARY KEY,
    name           TEXT NOT NULL,
    markup_percent INTEGER NOT NULL DEFAULT 0
);

-- Клиенты и заказы -------------------------------------------

CREATE TABLE IF NOT EXISTS customers (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    telegram_id INTEGER UNIQUE NOT NULL,
    name        TEXT,
    phone       TEXT,
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS orders (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id      INTEGER NOT NULL REFERENCES customers(id),
    status           TEXT NOT NULL DEFAULT 'new'
                     CHECK (status IN ('new', 'confirmed', 'in_work', 'done', 'cancelled')),
    delivery_address TEXT,
    delivery_date    TEXT,
    total_price      INTEGER NOT NULL DEFAULT 0,   -- копейки
    raw_text         TEXT,                          -- исходное сообщение клиента
    created_at       TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS order_items (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id     INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    product_type TEXT NOT NULL REFERENCES product_types(code),
    width_mm     INTEGER NOT NULL,
    height_mm    INTEGER NOT NULL,
    sashes       INTEGER NOT NULL,
    opening      TEXT NOT NULL REFERENCES opening_types(code),
    profile      TEXT NOT NULL REFERENCES profiles(code),
    color        TEXT NOT NULL REFERENCES colors(code),
    quantity     INTEGER NOT NULL CHECK (quantity > 0),
    unit_price   INTEGER NOT NULL                   -- копейки
);
