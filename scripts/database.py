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


def _migrate_order_items_tax_rate(db):
    """Ergänzt order_items.tax_rate in bestehenden Datenbanken."""
    spalten = {
        row["name"]
        for row in db.execute("PRAGMA table_info(order_items)").fetchall()
    }
    if "tax_rate" not in spalten:
        db.execute(
            """
            ALTER TABLE order_items
            ADD COLUMN tax_rate INTEGER NOT NULL DEFAULT 7
                CHECK (tax_rate IN (7, 19))
            """
        )
        db.execute(
            """
            UPDATE order_items
            SET tax_rate = COALESCE(
                (SELECT p.tax_rate FROM products p WHERE p.id = order_items.product_id),
                7
            )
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
        _migrate_order_items_tax_rate(db)
        db.executescript(produktliste)
        db.commit()