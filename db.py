import sqlite3
from contextlib import closing
from datetime import datetime

DB_NAME = "currency_rates.db"


def init_db():
    with closing(sqlite3.connect(DB_NAME)) as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS currency_rates (
                id INTEGER PRIMARY KEY,
                target_currency TEXT UNIQUE NOT NULL,
                rate REAL NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        connection.commit()


def save_rate(id: int, target_currency: str, rate: float):
    with closing(sqlite3.connect(DB_NAME)) as connection:
        connection.execute(
            """
            INSERT INTO currency_rates (id, target_currency, rate, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                target_currency = excluded.target_currency,
                rate = excluded.rate,
                updated_at = excluded.updated_at
        """,
            (id, target_currency, rate, datetime.now().isoformat(timespec="seconds")),
        )
        connection.commit()


def get_saved_rate(target_currency: str) -> float | None:
    with closing(sqlite3.connect(DB_NAME)) as connection:
        result = connection.execute(
            "SELECT rate FROM currency_rates WHERE target_currency = ?",
            (target_currency,),
        ).fetchone()
    return result[0] if result else None
