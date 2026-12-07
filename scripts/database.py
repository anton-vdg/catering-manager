"""SQLite-Verbindungen und Vorbereitung der Datenbank."""

import sqlite3
from contextlib import closing

from .config import BASE_DIR, DB_PATH


def connect_db():
    """Öffnet eine SQLite-Verbindung mit den benötigten Einstellungen."""
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def init_db():
    """
    Bereitet die Datenbank vor.

    Übernimmt die bisherigen Anpassungen älterer Datenbanken
    und führt schema.sql sowie produktliste.sql aus.
    """
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    with closing(connect_db()) as db:
        spalten = [
            zeile[1]
            for zeile in db.execute("PRAGMA table_info(products)")
        ]

        if spalten:
            if "active" not in spalten:
                db.execute(
                    "ALTER TABLE products "
                    "ADD COLUMN active INTEGER NOT NULL DEFAULT 1"
                )

            if "category_id" not in spalten:
                db.execute(
                    "ALTER TABLE products "
                    "ADD COLUMN category_id INTEGER REFERENCES categories(id)"
                )

            if "tax_rate" not in spalten:
                db.execute(
                    "ALTER TABLE products "
                    "ADD COLUMN tax_rate INTEGER NOT NULL DEFAULT 19"
                )

            if "bundle_persons" not in spalten:
                db.execute(
                    "ALTER TABLE products ADD COLUMN bundle_persons INTEGER"
                )

        positionsspalten = [
            zeile[1]
            for zeile in db.execute("PRAGMA table_info(order_items)")
        ]

        if positionsspalten and "bundle_id" not in positionsspalten:
            db.execute(
                "ALTER TABLE order_items ADD COLUMN bundle_id INTEGER"
            )

        bundlespalten = [
            zeile[1]
            for zeile in db.execute("PRAGMA table_info(bundle_items)")
        ]

        if bundlespalten and "quantity" not in bundlespalten:
            db.execute("DROP TABLE bundle_items")

        db.executescript(
            (BASE_DIR / "db" / "schema.sql").read_text(encoding="utf-8")
        )

        auftragsspalten = [
            zeile[1]
            for zeile in db.execute("PRAGMA table_info(orders)")
        ]

        if "notes" not in auftragsspalten:
            db.execute("ALTER TABLE orders ADD COLUMN notes TEXT")

        kundenspalten = [
            zeile[1]
            for zeile in db.execute("PRAGMA table_info(customers)")
        ]

        if "notes" not in kundenspalten:
            db.execute(
                "ALTER TABLE customers "
                "ADD COLUMN notes TEXT NOT NULL DEFAULT ''"
            )

        db.executescript(
            (BASE_DIR / "db" / "produktliste.sql").read_text(encoding="utf-8")
        )

        db.commit()