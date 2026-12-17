"""SQLite-Verbindungen und Initialisierung einer neuen Datenbank."""

import sqlite3
from contextlib import closing

from .config import BASE_DIR, DB_PATH


def _unicode_lower(text):
    """Unicode-fähiges lower() für SQLite (inkl. Ä, Ö, Ü)."""
    return text.lower() if text is not None else None


def connect_db():
    """Öffnet eine SQLite-Verbindung mit den benötigten Einstellungen."""
    connection = sqlite3.connect(DB_PATH, timeout=15)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 15000")
    connection.create_function("lower", 1, _unicode_lower)
    return connection


def _migrate_orders_time_end(db):
    """Ergänzt orders.order_time_end in bestehenden Datenbanken."""
    spalten = {
        row["name"]
        for row in db.execute("PRAGMA table_info(orders)").fetchall()
    }
    if "order_time_end" not in spalten:
        db.execute(
            """
            ALTER TABLE orders
            ADD COLUMN order_time_end TEXT NOT NULL DEFAULT ''
            """
        )


def init_db():
    """Erstellt die Tabellen und lädt die Produkt-Startdaten."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    schema = (BASE_DIR / "db" / "schema.sql").read_text(
        encoding="utf-8"
    )
    produktliste = (BASE_DIR / "db" / "produktliste.sql").read_text(
        encoding="utf-8"
    )

    with closing(connect_db()) as db:
        db.execute("PRAGMA journal_mode = WAL")
        db.executescript(schema)
        _migrate_orders_time_end(db)
        db.executescript(produktliste)
        db.commit()