"""Automatische SQLite-Sicherungen und deren Aufbewahrung."""

import sqlite3
import time
from contextlib import closing
from datetime import datetime

from .config import (
    BACKUP_DIR,
    BACKUP_INTERVAL_SECONDS,
    BACKUP_PREFIX,
)
from .database import connect_db


def backup_db():
    """Erstellt und prüft eine konsistente SQLite-Vollsicherung."""
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)

    ziel = BACKUP_DIR / (
        f"{BACKUP_PREFIX}{datetime.now():%Y-%m-%d_%H-%M-%S-%f}.db"
    )
    temp = ziel.with_suffix(".tmp")

    try:
        with closing(connect_db()) as quelle, closing(
            sqlite3.connect(temp)
        ) as kopie:
            quelle.backup(kopie)

            ergebnis = kopie.execute(
                "PRAGMA integrity_check"
            ).fetchone()[0]

            if ergebnis != "ok":
                raise RuntimeError(f"Backup fehlerhaft: {ergebnis}")

        # Erst die vollständig geprüfte Sicherung als .db bereitstellen.
        temp.replace(ziel)

    except Exception:
        temp.unlink(missing_ok=True)
        raise

    delete_old_backups()
    return ziel


def delete_old_backups():
    """
    Aufbewahrung:
    - letzte 24 Stunden: alle Sicherungen
    - bis 7 Tage: eine Sicherung pro Stunde
    - bis 30 Tage: eine Sicherung pro Tag
    - neueste Sicherung: bleibt immer erhalten
    """
    backups = sorted(
        BACKUP_DIR.glob(f"{BACKUP_PREFIX}*.db"),
        key=lambda pfad: pfad.stat().st_mtime,
        reverse=True,
    )

    if not backups:
        return

    jetzt = time.time()
    behalten = {backups[0]}
    belegte_gruppen = set()

    for pfad in backups:
        zeitstempel = pfad.stat().st_mtime
        alter = jetzt - zeitstempel

        if alter <= 24 * 60 * 60:
            behalten.add(pfad)
            continue

        zeit = datetime.fromtimestamp(zeitstempel)

        if alter <= 7 * 24 * 60 * 60:
            gruppe = ("stunde", zeit.strftime("%Y-%m-%d_%H"))
        elif alter <= 30 * 24 * 60 * 60:
            gruppe = ("tag", zeit.strftime("%Y-%m-%d"))
        else:
            continue

        if gruppe not in belegte_gruppen:
            belegte_gruppen.add(gruppe)
            behalten.add(pfad)

    for pfad in backups:
        if pfad not in behalten:
            pfad.unlink(missing_ok=True)


def backup_needed(aktuelle_version, gesicherte_version):
    """Sichert beim Start, bei Änderungen oder fehlenden Sicherungen."""
    return (
        gesicherte_version is None
        or aktuelle_version != gesicherte_version
        or not any(BACKUP_DIR.glob(f"{BACKUP_PREFIX}*.db"))
    )


def backup_loop():
    """Prüft regelmäßig auf Änderungen und bereinigt Sicherungen."""
    beobachter = None
    gesicherte_version = None

    while True:
        try:
            if beobachter is None:
                beobachter = connect_db()
                gesicherte_version = None

            # Immer auf derselben Beobachter-Verbindung vergleichen.
            aktuelle_version = beobachter.execute(
                "PRAGMA data_version"
            ).fetchone()[0]

            if backup_needed(aktuelle_version, gesicherte_version):
                ziel = backup_db()

                # Änderungen während des Backups führen beim nächsten
                # Durchlauf gegebenenfalls zu einer weiteren Sicherung.
                gesicherte_version = aktuelle_version
                print(f"Backup angelegt: {ziel.name}")
            else:
                delete_old_backups()

        except Exception as fehler:
            print(f"Backup oder Bereinigung fehlgeschlagen: {fehler}")

            if beobachter is not None:
                try:
                    beobachter.close()
                except sqlite3.Error:
                    pass

                beobachter = None

        time.sleep(BACKUP_INTERVAL_SECONDS)