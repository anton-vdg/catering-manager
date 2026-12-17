"""Zentrale Einstellungen und Dateipfade."""

import os
import subprocess
import sys
from pathlib import Path


def _is_frozen():
    """True, wenn die Anwendung als gebündelte PyInstaller-EXE läuft."""
    return getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS")


# Programmdateien (templates, static, db):
# - normal: Projektordner
# - als EXE: PyInstaller-Ressourcenordner (_internal)
BASE_DIR = (
    Path(sys._MEIPASS)
    if _is_frozen()
    else Path(__file__).resolve().parent.parent
)

# Nutzerdaten (data/, login.txt):
# - normal: Projektordner
# - als EXE: direkt neben der Catering-Manager.exe
DATA_DIR = (
    Path(sys.executable).resolve().parent
    if _is_frozen()
    else BASE_DIR
)

DB_PATH = DATA_DIR / "data" / "products.db"

BACKUP_DIR = DATA_DIR / "data" / "backups"
BACKUP_PREFIX = "products_"
BACKUP_INTERVAL_SECONDS = 5 * 60

FONT_DIR = BASE_DIR / "static" / "fonts"
LOGIN_FILE = DATA_DIR / "login.txt"
VERSION_FILE = BASE_DIR / "VERSION"
GITHUB_REPO = "anton-vdg/catering-manager"


def _lade_version():
    """Liest die aktuelle Versionsnummer (lokal aus Git-Tag, sonst aus VERSION)."""
    if not _is_frozen():
        try:
            ergebnis = subprocess.run(
                ["git", "describe", "--tags", "--abbrev=0"],
                cwd=BASE_DIR,
                capture_output=True,
                text=True,
                timeout=2,
                check=True,
            )
            tag = ergebnis.stdout.strip()
            if tag:
                return tag
        except (OSError, subprocess.SubprocessError):
            pass

    try:
        return VERSION_FILE.read_text(encoding="utf-8").strip() or "dev"
    except OSError:
        return "dev"


APP_VERSION = _lade_version()


def _lade_zugangsdaten():
    """Liest Benutzername und Passwort aus Umgebungsvariablen oder login.txt."""
    env_user = os.environ.get("CATERING_USER", "")
    env_pass = os.environ.get("CATERING_PASS", "")
    if env_user or env_pass:
        return env_user, env_pass

    if not LOGIN_FILE.is_file():
        return "", ""

    user = ""
    password = ""
    try:
        zeilen = LOGIN_FILE.read_text(encoding="utf-8-sig").splitlines()
    except OSError:
        return "", ""

    for zeile in zeilen:
        text = zeile.strip()
        if not text or text.startswith("#") or "=" not in text:
            continue

        schluessel, wert = text.split("=", 1)
        schluessel = schluessel.strip().upper()
        wert = wert.strip()
        if len(wert) >= 2 and wert[0] == wert[-1] and wert[0] in ("'", '"'):
            wert = wert[1:-1]

        if schluessel in ("BENUTZER", "CATERING_USER", "USER"):
            user = wert
        elif schluessel in ("PASSWORT", "CATERING_PASS", "PASS", "PASSWORD"):
            password = wert

    return user, password


APP_USER, APP_PASS = _lade_zugangsdaten()

HOST = "0.0.0.0"
PORT = 5001
