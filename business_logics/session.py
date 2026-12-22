"""
Модуль управления пользовательскими сессиями.
Сессии хранятся в оперативной памяти, а данные пользователя
теперь берутся из базы данных SQLite.
"""

import uuid
from . import storage

# Хранилище сессий: {session_id (str): user_id (int)}
_sessions = {}


def create_session(user_id: int) -> str:
    """
    Создаёт новую сессию для пользователя.

    :param user_id: ID пользователя.
    :return: Уникальный идентификатор сессии (UUID).
    """
    sid = str(uuid.uuid4())
    _sessions[sid] = user_id
    return sid


def get_user(sid: str):
    """
    Возвращает пользователя по ID сессии, делая запрос в БД.

    :param sid: Идентификатор сессии.
    :return: Словарь с данными пользователя или None.
    """
    if not sid:
        return None
    uid = _sessions.get(sid)
    if uid is None:
        return None

    # Ищем пользователя в базе данных
    conn = storage.get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE id = ?", (uid,))
    row = cursor.fetchone()
    conn.close()

    if row:
        return dict(row)
    return None


def destroy(sid: str):
    """
    Удаляет сессию (выход из системы).

    :param sid: Идентификатор сессии.
    """
    _sessions.pop(sid, None)