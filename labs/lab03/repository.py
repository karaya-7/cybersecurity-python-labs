"""Параметризовані SQL-запити до SQLite."""

import sqlite3

from .database import get_connection


def _row_to_dict(row: sqlite3.Row) -> dict:
    return dict(row)


# --- Категорії ---


def create_category(name: str) -> dict:
    connection = get_connection()
    try:
        with connection:
            cursor = connection.execute(
                "INSERT INTO categories (name) VALUES (?)", (name,)
            )
            cat_id = cursor.lastrowid
    finally:
        connection.close()
    return {"id": cat_id, "name": name}


def list_categories() -> list[dict]:
    connection = get_connection()
    try:
        rows = connection.execute(
            "SELECT id, name FROM categories ORDER BY id ASC"
        ).fetchall()
        return [_row_to_dict(r) for r in rows]
    finally:
        connection.close()


def delete_category(category_id: int) -> None:
    connection = get_connection()
    try:
        with connection:
            connection.execute(
                "DELETE FROM categories WHERE id = ?", (category_id,)
            )
    finally:
        connection.close()


def category_exists(category_id: int) -> bool:
    connection = get_connection()
    try:
        row = connection.execute(
            "SELECT 1 FROM categories WHERE id = ?", (category_id,)
        ).fetchone()
        return row is not None
    finally:
        connection.close()


def category_has_records(category_id: int) -> bool:
    connection = get_connection()
    try:
        row = connection.execute(
            "SELECT 1 FROM records WHERE category_id = ? LIMIT 1",
            (category_id,),
        ).fetchone()
        return row is not None
    finally:
        connection.close()


# --- Записи ---

_RECORD_SELECT = (
    "SELECT r.id, r.code, r.title, r.category_id, r.value, r.status, "
    "c.name AS category_name "
    "FROM records r JOIN categories c ON c.id = r.category_id "
)


def get_record(record_id: int) -> dict | None:
    connection = get_connection()
    try:
        row = connection.execute(
            _RECORD_SELECT + "WHERE r.id = ?", (record_id,)
        ).fetchone()
        return _row_to_dict(row) if row else None
    finally:
        connection.close()


def create_record(payload: dict) -> dict:
    connection = get_connection()
    try:
        with connection:
            cursor = connection.execute(
                "INSERT INTO records "
                "(code, title, category_id, value, status) "
                "VALUES (?, ?, ?, ?, ?)",
                (
                    payload["code"],
                    payload["title"],
                    payload["category_id"],
                    payload["value"],
                    payload["status"],
                ),
            )
            new_id = cursor.lastrowid
    finally:
        connection.close()
    return get_record(new_id)


def replace_record(record_id: int, payload: dict) -> dict | None:
    connection = get_connection()
    try:
        with connection:
            cursor = connection.execute(
                "UPDATE records SET code=?, title=?, category_id=?, "
                "value=?, status=? WHERE id = ?",
                (
                    payload["code"],
                    payload["title"],
                    payload["category_id"],
                    payload["value"],
                    payload["status"],
                    record_id,
                ),
            )
            if cursor.rowcount == 0:
                return None
    finally:
        connection.close()
    return get_record(record_id)


def delete_record(record_id: int) -> bool:
    connection = get_connection()
    try:
        with connection:
            cursor = connection.execute(
                "DELETE FROM records WHERE id = ?", (record_id,)
            )
            return cursor.rowcount > 0
    finally:
        connection.close()


def list_records(
    category_id: int | None = None,
    status: str | None = None,
    min_value: float | None = None,
    q: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> list[dict]:
    sql = _RECORD_SELECT
    where = []
    params: list = []

    if category_id is not None:
        where.append("r.category_id = ?")
        params.append(category_id)
    if status is not None:
        where.append("r.status = ?")
        params.append(status)
    if min_value is not None:
        where.append("r.value >= ?")
        params.append(min_value)
    if q is not None:
        where.append("instr(r.title, ?) > 0")
        params.append(q)

    if where:
        sql += "WHERE " + " AND ".join(where) + " "
    sql += "ORDER BY r.id ASC LIMIT ? OFFSET ?"
    params.extend([limit, offset])

    connection = get_connection()
    try:
        rows = connection.execute(sql, params).fetchall()
        return [_row_to_dict(r) for r in rows]
    finally:
        connection.close()


def bulk_create_records(payloads: list[dict]) -> list[dict]:
    connection = get_connection()
    new_ids: list[int] = []
    try:
        with connection:
            for p in payloads:
                cursor = connection.execute(
                    "INSERT INTO records "
                    "(code, title, category_id, value, status) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (
                        p["code"],
                        p["title"],
                        p["category_id"],
                        p["value"],
                        p["status"],
                    ),
                )
                new_ids.append(cursor.lastrowid)
    finally:
        connection.close()
    return [get_record(i) for i in new_ids]
