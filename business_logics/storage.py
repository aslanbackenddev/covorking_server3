"""
Модуль работы с базой данных SQLite.
Хранит зоны (залы), места (привязанные к зонам) и брони.
"""

import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "coworking.db")


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT DEFAULT 'user'
        );
        CREATE TABLE IF NOT EXISTS zones (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            address TEXT,
            floor TEXT
        );
        CREATE TABLE IF NOT EXISTS places (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            zone_id INTEGER NOT NULL,
            row_num INTEGER NOT NULL,
            seat_num INTEGER NOT NULL,
            price INTEGER NOT NULL,
            FOREIGN KEY (zone_id) REFERENCES zones(id)
        );
        CREATE TABLE IF NOT EXISTS bookings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            place_id INTEGER,
            date TEXT,
            start TEXT,
            end TEXT,
            status TEXT DEFAULT 'active',
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (place_id) REFERENCES places(id)
        );
    """)

    cursor.execute("SELECT COUNT(*) FROM users")
    if cursor.fetchone()[0] == 0:
        cursor.execute("INSERT INTO users (name, email, password, role) VALUES (?, ?, ?, ?)",
                       ("Администратор", "admin@coworking.ru", "admin123", "admin"))
        cursor.execute("INSERT INTO users (name, email, password, role) VALUES (?, ?, ?, ?)",
                       ("Иван", "ivan@mail.ru", "12345", "user"))

    cursor.execute("SELECT COUNT(*) FROM zones")
    if cursor.fetchone()[0] == 0:
        zones = [
            ("Зона «У окна»", "г. Москва, ул. Пример, 1, БЦ «Офис»", "1 этаж"),
            ("Зона «Переговорная»", "г. Москва, ул. Пример, 1, БЦ «Офис»", "2 этаж"),
            ("Зона «Тихая»", "г. Москва, ул. Пример, 1, БЦ «Офис»", "3 этаж"),
        ]
        for name, address, floor in zones:
            cursor.execute("INSERT INTO zones (name, address, floor) VALUES (?, ?, ?)",
                           (name, address, floor))

        # 3 зоны × 15 мест (3 ряда × 5 мест)
        for zone_id in (1, 2, 3):
            base_price = {1: 500, 2: 600, 3: 400}[zone_id]
            for row in range(1, 4):
                for seat in range(1, 6):
                    price = base_price if row < 3 else base_price + 100
                    cursor.execute(
                        "INSERT INTO places (zone_id, row_num, seat_num, price) VALUES (?, ?, ?, ?)",
                        (zone_id, row, seat, price),
                    )

    conn.commit()
    conn.close()


init_db()