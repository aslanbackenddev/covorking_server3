"""
Модуль бизнес-логики приложения «Коворкинг».
"""
import sqlite3
from datetime import datetime, time
from . import storage

SLOTS = [
    ("10:00", "12:00"),
    ("12:00", "14:00"),
    ("14:00", "16:00"),
    ("16:00", "18:00"),
    ("18:00", "20:00"),
    ("20:00", "22:00"),
]


def _parse_time(hhmm: str) -> time:
    return datetime.strptime(hhmm, "%H:%M").time()


def _overlaps(start1, end1, start2, end2) -> bool:
    return start1 < end2 and start2 < end1


def register_user(name: str, email: str, password: str):
    if not name or not email or not password:
        return False, "Все поля обязательны"
    conn = storage.get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("INSERT INTO users (name, email, password) VALUES (?, ?, ?)", (name, email, password))
        conn.commit()
        return True, {"id": cursor.lastrowid, "name": name, "email": email, "role": "user"}
    except sqlite3.IntegrityError:
        return False, "Пользователь с таким email уже существует"
    finally:
        conn.close()


def authenticate(email: str, password: str):
    conn = storage.get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE email = ? AND password = ?", (email, password))
    row = cursor.fetchone()
    conn.close()
    if row:
        return True, dict(row)
    return False, "Неверный email или пароль"


def list_zones():
    conn = storage.get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM zones")
    zones = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return True, zones


def get_zone(zone_id: int):
    conn = storage.get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM zones WHERE id = ?", (zone_id,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


def list_places_by_zone(zone_id: int):
    conn = storage.get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM places WHERE zone_id = ? ORDER BY row_num, seat_num", (zone_id,))
    places = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return places


def get_busy_places(zone_id: int, date: str, start: str, end: str):
    conn = storage.get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """SELECT b.place_id, b.start, b.end
           FROM bookings b
           JOIN places p ON p.id = b.place_id
           WHERE p.zone_id = ? AND b.date = ? AND b.status = 'active'""",
        (zone_id, date),
    )
    bookings = cursor.fetchall()
    conn.close()

    t_start = _parse_time(start)
    t_end = _parse_time(end)
    busy = set()
    for b in bookings:
        if _overlaps(t_start, t_end, _parse_time(b["start"]), _parse_time(b["end"])):
            busy.add(b["place_id"])
    return busy


def list_places(date: str = None, start: str = None, end: str = None, hide_booked: bool = False):
    conn = storage.get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT p.*, z.name AS zone_name
        FROM places p LEFT JOIN zones z ON z.id = p.zone_id
        ORDER BY p.zone_id, p.row_num, p.seat_num
    """)
    places = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return True, places


def add_place(name: str, description: str, price: int, requester):
    if not requester or requester.get("role") != "admin":
        return False, "Недостаточно прав"
    conn = storage.get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM zones ORDER BY id LIMIT 1")
    row = cursor.fetchone()
    zone_id = row["id"] if row else 1
    cursor.execute("INSERT INTO places (zone_id, row_num, seat_num, price) VALUES (?, ?, ?, ?)",
                   (zone_id, 99, 99, price))
    conn.commit()
    place_id = cursor.lastrowid
    conn.close()
    return True, {"id": place_id, "name": name, "description": description, "price": price}


def delete_place(place_id: int, requester):
    if not requester or requester.get("role") != "admin":
        return False, "Недостаточно прав"
    conn = storage.get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM bookings WHERE place_id = ? AND status = 'active'", (place_id,))
    if cursor.fetchone():
        conn.close()
        return False, "Есть активные брони на это место"
    cursor.execute("DELETE FROM places WHERE id = ?", (place_id,))
    conn.commit()
    conn.close()
    return True, {"deleted_id": place_id}


def create_booking(user_id: int, place_id: int, date: str, start: str, end: str):
    try:
        datetime.strptime(date, "%Y-%m-%d")
        t_start = _parse_time(start)
        t_end = _parse_time(end)
    except (ValueError, TypeError):
        return False, "Некорректный формат даты или времени"

    if t_end <= t_start:
        return False, "Время окончания должно быть позже начала"

    conn = storage.get_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM bookings WHERE place_id = ? AND date = ? AND status = 'active'", (place_id, date))
    for b in cursor.fetchall():
        if _overlaps(t_start, t_end, _parse_time(b["start"]), _parse_time(b["end"])):
            conn.close()
            return False, "Это место уже занято на выбранное время"

    cursor.execute("""
        INSERT INTO bookings (user_id, place_id, date, start, end, status)
        VALUES (?, ?, ?, ?, ?, 'active')
    """, (user_id, place_id, date, start, end))
    conn.commit()
    booking_id = cursor.lastrowid
    conn.close()
    return True, {"id": booking_id, "user_id": user_id, "place_id": place_id,
                  "date": date, "start": start, "end": end}


def list_user_bookings(user_id: int):
    conn = storage.get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT b.*, p.row_num, p.seat_num, p.price, z.name AS zone_name
        FROM bookings b
        LEFT JOIN places p ON p.id = b.place_id
        LEFT JOIN zones z ON z.id = p.zone_id
        WHERE b.user_id = ? AND b.status = 'active'
        ORDER BY b.date, b.start
    """, (user_id,))
    result = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return True, result


def list_all_bookings(requester):
    if not requester or requester.get("role") != "admin":
        return False, "Недостаточно прав"
    conn = storage.get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT b.*, p.row_num, p.seat_num, z.name AS zone_name
        FROM bookings b
        LEFT JOIN places p ON p.id = b.place_id
        LEFT JOIN zones z ON z.id = p.zone_id
        ORDER BY b.date, b.start
    """)
    result = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return True, result


def cancel_booking(booking_id: int, user_id: int, is_admin: bool = False):
    conn = storage.get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM bookings WHERE id = ? AND status = 'active'", (booking_id,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        return False, "Бронь не найдена"
    booking = dict(row)
    if not is_admin and booking["user_id"] != user_id:
        conn.close()
        return False, "Нет прав на отмену этой брони"
    cursor.execute("UPDATE bookings SET status = 'cancelled' WHERE id = ?", (booking_id,))
    conn.commit()
    conn.close()
    return True, booking