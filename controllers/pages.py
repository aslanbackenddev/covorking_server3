"""
Контроллер для отдачи HTML-страниц.

Отвечает за рендеринг шаблонов, обработку GET- и POST-запросов
(формы входа, регистрации, бронирования), а также за управление
сессиями пользователей через бизнес-логику.
"""

import os
import urllib.parse
from business_logics import booking_service, session
from datetime import date as date_cls

# Определение абсолютного пути к директории с шаблонами
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATES_DIR = os.path.join(BASE_DIR, "templates")


def render_page(filename: str, context: dict = None) -> str:
    """
    Читает HTML-шаблон из папки templates и подставляет контекст.

    :param filename: Имя файла шаблона (например, 'index.html').
    :param context: Словарь с данными для подстановки (ключ -> значение).
    :return: Строка с готовым HTML-кодом или сообщение об ошибке 404.
    """
    filepath = os.path.join(TEMPLATES_DIR, filename)
    if os.path.exists(filepath) and os.path.isfile(filepath):
        with open(filepath, "r", encoding="utf-8") as f:
            html = f.read()
        if context:
            for k, v in context.items():
                html = html.replace("{{" + k + "}}", str(v))
        return html
    return "<h1>404 — Файл не найден</h1>"


def _get_current_user(environ):
    """
    Извлекает текущего пользователя из cookie сессии.

    :param environ: Словарь WSGI с параметрами запроса.
    :return: Словарь с данными пользователя или None, если сессия не найдена.
    """
    cookie = environ.get("HTTP_COOKIE", "")
    sid = None
    for part in cookie.split(";"):
        part = part.strip()
        if part.startswith("sid="):
            sid = part[4:]
            break
    return session.get_user(sid)


def index(environ, start_response):
    """
    Отдаёт главную страницу приложения.

    :return: Кортеж (HTML-строка, статус, MIME-тип).
    """
    return render_page("index.html"), "200 OK", "text/html; charset=utf-8"


def login(environ, start_response):
    """
    Обрабатывает вход пользователя.

    GET-запрос возвращает форму входа.
    POST-запрос проверяет введённые email и пароль. При успехе
    создаёт сессию, устанавливает cookie и перенаправляет на /workspaces.

    :return: Кортеж (HTML/байты, статус, MIME-тип).
    """
    if environ.get("REQUEST_METHOD") == "GET":
        return render_page("login.html"), "200 OK", "text/html; charset=utf-8"

    size = int(environ.get("CONTENT_LENGTH", "0") or 0)
    body = environ["wsgi.input"].read(size).decode("utf-8")
    form = {k: v[0] for k, v in urllib.parse.parse_qs(body).items()}

    ok, result = booking_service.authenticate(form.get("email", ""), form.get("password", ""))
    if not ok:
        html = render_page("login.html").replace("</h1>", f"</h1><p style='color:red'>{result}</p>", 1)
        return html, "200 OK", "text/html; charset=utf-8"

    sid = session.create_session(result["id"])
    start_response("302 Found", [
        ("Location", "/workspaces"),
        ("Set-Cookie", f"sid={sid}; Path=/; HttpOnly"),
        ("Content-Length", "0"),
    ])
    return [b""]


def register(environ, start_response):
    """
    Обрабатывает регистрацию нового пользователя.

    GET-запрос возвращает форму регистрации.
    POST-запрос создаёт нового пользователя в хранилище.
    При успехе автоматически авторизует его и перенаправляет на /workspaces.

    :return: Кортеж (HTML/байты, статус, MIME-тип).
    """
    if environ.get("REQUEST_METHOD") == "GET":
        return render_page("register.html"), "200 OK", "text/html; charset=utf-8"

    size = int(environ.get("CONTENT_LENGTH", "0") or 0)
    body = environ["wsgi.input"].read(size).decode("utf-8")
    form = {k: v[0] for k, v in urllib.parse.parse_qs(body).items()}

    ok, result = booking_service.register_user(
        form.get("name", ""), form.get("email", ""), form.get("password", "")
    )
    if not ok:
        html = render_page("register.html").replace("</h1>", f"</h1><p style='color:red'>{result}</p>", 1)
        return html, "200 OK", "text/html; charset=utf-8"

    sid = session.create_session(result["id"])
    start_response("302 Found", [
        ("Location", "/workspaces"),
        ("Set-Cookie", f"sid={sid}; Path=/; HttpOnly"),
        ("Content-Length", "0"),
    ])
    return [b""]


def workspaces(environ, start_response):
    """Афиша зон: карточки в стиле .item, внутри — синие кнопки-слоты."""
    user = _get_current_user(environ)
    is_admin = user and user.get("role") == "admin"
    today = date_cls.today().isoformat()

    ok, zones = booking_service.list_zones()
    cards_html = ""

    for z in zones:
        places = booking_service.list_places_by_zone(z["id"])
        min_price = min((p["price"] for p in places), default=0)

        slots_html = ""
        for start, end in booking_service.SLOTS:
            slots_html += f"""
            <a href="/workspaces/hall?zone_id={z['id']}&date={today}&start={start}&end={end}"
               style="display:inline-block; background:#2563eb; color:#fff; text-decoration:none;
                      padding:8px 14px; border-radius:8px; margin:4px; font-size:0.95em; text-align:center;">
                <b>{start}</b><br><small style="font-size:0.8em; opacity:0.9;">от {min_price} ₽</small>
            </a>
            """

        cards_html += f"""
        <div class="item" style="flex-direction:column; align-items:stretch; gap:12px;">
            <div style="display:flex; justify-content:space-between; align-items:baseline; flex-wrap:wrap; gap:10px;">
                <span class="name">{z['name']}</span>
                <span class="price">{z.get('floor', '')}</span>
            </div>
            <div style="color:#666; font-size:0.95em; margin-top:-8px;">{z.get('address', '')}</div>
            <div style="margin-top:8px;">{slots_html}</div>
        </div>
        """

    admin_link = '<a href="/admin" style="color: red; font-weight: bold; margin-right: 15px;">Админ-панель</a>' if is_admin else ""

    html = render_page("workspaces.html", {
        "places_list": cards_html,
        "admin_link": admin_link,
    })
    return html, "200 OK", "text/html; charset=utf-8"


def bookings(environ, start_response):
    user = _get_current_user(environ)
    if not user:
        start_response("302 Found", [("Location", "/login"), ("Content-Length", "0")])
        return [b""]

    ok, user_bookings = booking_service.list_user_bookings(user["id"])
    items_html = ""
    for b in user_bookings:
        zone_name = b.get("zone_name") or "Зона"
        row_num = b.get("row_num") or "?"
        seat_num = b.get("seat_num") or "?"
        items_html += f"""
        <div class="item" data-id="{b['id']}">
            <div class="info">
                <span class="name">{zone_name} — ряд {row_num}, место {seat_num}</span>
                <span class="price">{b['date']} | {b['start']}–{b['end']}</span>
            </div>
            <button class="btn-cancel" onclick="cancelBooking({b['id']})">Отменить</button>
        </div>
        """
    html = render_page("bookings.html", {"bookings_list": items_html})
    return html, "200 OK", "text/html; charset=utf-8"


def booking_new(environ, start_response):
    """
    Обрабатывает создание новой брони.

    GET-запрос возвращает форму бронирования (place_id берётся из query-string).
    POST-запрос вызывает бизнес-логику создания брони.
    При успехе перенаправляет в «Мои брони», при ошибке (занятое время)
    возвращает форму с сообщением об ошибке.

    :return: Кортеж (HTML/байты, статус, MIME-тип).
    """
    user = _get_current_user(environ)
    if not user:
        return "Необходимо войти", "401 Unauthorized", "text/plain"

    if environ.get("REQUEST_METHOD") == "GET":
        qs = urllib.parse.parse_qs(environ.get("QUERY_STRING", ""))
        place_id = qs.get("place_id", ["1"])[0]
        date = qs.get("date", [date_cls.today().isoformat()])[0]
        start = qs.get("start", ["10:00"])[0]
        end = qs.get("end", ["12:00"])[0]
        return render_page(
            "booking_new.html", {
                "place_id": place_id, "date": date, "start": start, "end": end,
            }
        ), "200 OK", "text/html; charset=utf-8"

    size = int(environ.get("CONTENT_LENGTH", "0") or 0)
    body = environ["wsgi.input"].read(size).decode("utf-8")
    form = {k: v[0] for k, v in urllib.parse.parse_qs(body).items()}

    place_id = int(form.get("place_id", 0))
    date = form.get("date", "")
    start = form.get("start", "")
    end = form.get("end", "")

    ok, result = booking_service.create_booking(user["id"], place_id, date, start, end)
    if not ok:
        html = render_page(
            "booking_new.html", {
                "place_id": place_id, "date": date, "start": start, "end": end,
            }
        ).replace("</h1>", f"</h1><p style='color:red'>{result}</p>", 1)
        return html, "200 OK", "text/html; charset=utf-8"

    start_response("302 Found", [("Location", "/bookings"), ("Content-Length", "0")])
    return [b""]


def logout(environ, start_response):
    """
    Выполняет выход пользователя из системы.

    Удаляет текущую сессию, очищает cookie 'sid' и перенаправляет на главную.

    :return: Кортеж (байты, статус, MIME-тип).
    """
    cookie = environ.get("HTTP_COOKIE", "")
    for part in cookie.split(";"):
        part = part.strip()
        if part.startswith("sid="):
            session.destroy(part[4:])
            break
    start_response("302 Found", [
        ("Location", "/"),
        ("Set-Cookie", "sid=; Path=/; Max-Age=0"),
        ("Content-Length", "0"),
    ])
    return [b""]


def admin(environ, start_response):
    """
    Отдаёт панель администратора и обрабатывает действия с местами.

    Доступна только пользователям с ролью 'admin'.
    GET-запрос показывает форму добавления и списки мест/броней.
    POST-запрос обрабатывает добавление или удаление места
    в зависимости от скрытого поля 'action'.

    :return: Кортеж (HTML/байты, статус, MIME-тип).
    """
    user = _get_current_user(environ)
    if not user or user.get("role") != "admin":
        return "Доступ запрещён", "403 Forbidden", "text/plain"

    if environ.get("REQUEST_METHOD") == "POST":
        size = int(environ.get("CONTENT_LENGTH", "0") or 0)
        body = environ["wsgi.input"].read(size).decode("utf-8")
        form = {k: v[0] for k, v in urllib.parse.parse_qs(body).items()}

        action = form.get("action")
        if action == "add_place":
            name = form.get("name", "")
            desc = form.get("description", "")
            price = int(form.get("price", 0))
            ok, res = booking_service.add_place(name, desc, price, user)
            if not ok:
                return f"<h1>Ошибка</h1><p>{res}</p><a href='/admin'>Назад</a>", "400 Bad Request", "text/html"
        elif action == "delete_place":
            place_id = int(form.get("place_id", 0))
            ok, res = booking_service.delete_place(place_id, user)
            if not ok:
                return f"<h1>Ошибка</h1><p>{res}</p><a href='/admin'>Назад</a>", "400 Bad Request", "text/html"

        start_response("302 Found", [("Location", "/admin"), ("Content-Length", "0")])
        return [b""]

    ok_places, places = booking_service.list_places()
    ok_bookings, bookings = booking_service.list_all_bookings(user)

    places_html = "".join(f"""
        <div class="item">
            <div class="info"><span class="name">{p['name']}</span><span class="price">{p['price']} ₽</span></div>
            <form method="POST" action="/admin" style="display:inline;">
                <input type="hidden" name="action" value="delete_place">
                <input type="hidden" name="place_id" value="{p['id']}">
                <button type="submit" class="btn-cancel">Удалить</button>
            </form>
        </div>
    """ for p in places)

    bookings_html = ""
    if ok_bookings:
        for b in bookings:
            place = next((p for p in places if p["id"] == b["place_id"]), None)
            p_name = place["name"] if place else "?"
            bookings_html += f"""
            <div class="item">
                <div class="info"><span class="name">{p_name}</span><span class="price">Пользователь ID {b['user_id']} | {b['date']} {b['start']}-{b['end']} ({b['status']})</span></div>
            </div>
            """

    html = render_page("admin.html", {
        "places_list": places_html,
        "bookings_list": bookings_html
    })
    return html, "200 OK", "text/html; charset=utf-8"


def hall(environ, start_response):
    """Схема зала: сетка мест выбранной зоны на выбранный слот."""
    user = _get_current_user(environ)
    if not user:
        start_response("302 Found", [("Location", "/login"), ("Content-Length", "0")])
        return [b""]

    qs = urllib.parse.parse_qs(environ.get("QUERY_STRING", ""))
    zone_id = int(qs.get("zone_id", ["1"])[0])
    date = qs.get("date", [date_cls.today().isoformat()])[0]
    start = qs.get("start", ["10:00"])[0]
    end = qs.get("end", ["12:00"])[0]

    zone = booking_service.get_zone(zone_id)
    if not zone:
        return "<h1>Зона не найдена</h1>", "404 Not Found", "text/html; charset=utf-8"

    places = booking_service.list_places_by_zone(zone_id)
    busy = booking_service.get_busy_places(zone_id, date, start, end)

    rows = {}
    for p in places:
        rows.setdefault(p["row_num"], []).append(p)

    rows_html = ""
    for row_num in sorted(rows):
        seats_html = ""
        for p in rows[row_num]:
            if p["id"] in busy:
                seats_html += f'<span class="seat busy" title="Место {p["seat_num"]} — занято">✕</span>'
            else:
                seats_html += (
                    f'<a class="seat free" '
                    f'href="/bookings/new?place_id={p["id"]}&date={date}&start={start}&end={end}" '
                    f'title="Место {p["seat_num"]} — {p["price"]} ₽">{p["seat_num"]}</a>'
                )
        rows_html += f"""
        <div class="seat-row">
            <span class="row-label">Ряд {row_num}</span>
            <div class="seats">{seats_html}</div>
        </div>
        """

    html = render_page("hall.html", {
        "zone_name": zone["name"],
        "zone_address": zone.get("address", ""),
        "date": date,
        "start": start,
        "end": end,
        "rows_html": rows_html,
    })
    return html, "200 OK", "text/html; charset=utf-8"