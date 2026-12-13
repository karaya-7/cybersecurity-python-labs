"""Початкове заповнення бази з data/seed.json."""

import json
import logging
import sqlite3
from pathlib import Path

from .database import get_connection, initialize_database

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
LOG = logging.getLogger(__name__)

SEED_PATH = Path(__file__).resolve().parent / "data" / "seed.json"


def load_seed() -> dict:
    """Прочитати та повернути вміст seed.json."""
    with SEED_PATH.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def seed_database() -> None:
    """Заповнити порожню базу категоріями та записами в одній транзакції."""
    initialize_database()
    data = load_seed()
    categories = data["categories"]
    records = data["records"]

    connection = get_connection()
    try:
        existing = connection.execute(
            "SELECT COUNT(*) AS c FROM records"
        ).fetchone()["c"]
        if existing > 0:
            LOG.info(
                "База вже заповнена (%d записів). Нічого не змінено.",
                existing,
            )
            return

        with connection:
            connection.executemany(
                "INSERT INTO categories (id, name) VALUES (?, ?)",
                [(c["id"], c["name"]) for c in categories],
            )
            connection.executemany(
                "INSERT INTO records "
                "(code, title, category_id, value, status) "
                "VALUES (?, ?, ?, ?, ?)",
                [
                    (
                        r["code"],
                        r["title"],
                        r["category_id"],
                        r["value"],
                        r["status"],
                    )
                    for r in records
                ],
            )
        LOG.info(
            "Заповнено %d категорій та %d записів.",
            len(categories),
            len(records),
        )
    except sqlite3.IntegrityError as exc:
        connection.rollback()
        LOG.error("Помилка цілісності даних: %s", exc)
        raise
    finally:
        connection.close()


if __name__ == "__main__":
    seed_database()
