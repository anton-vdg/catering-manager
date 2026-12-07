"""SQLite-Verbindungen und Initialisierung einer neuen Datenbank."""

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
    """Erstellt die Tabellen und lädt die Produkt-Startdaten."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    schema = (BASE_DIR / "db" / "schema.sql").read_text(
        encoding="utf-8"
    )
    produktliste = (BASE_DIR / "db" / "produktliste.sql").read_text(
        encoding="utf-8"
    )

    with closing(connect_db()) as db:
        db.executescript(schema)
        db.executescript(produktliste)
        db.commit()