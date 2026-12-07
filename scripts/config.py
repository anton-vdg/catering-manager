"""Zentrale Einstellungen und Dateipfade."""

import os
from pathlib import Path


# config.py liegt in projekt/catering/.
# parent.parent zeigt deshalb auf den bisherigen Projektordner.
BASE_DIR = Path(__file__).resolve().parent.parent

DB_PATH = BASE_DIR / "data" / "products.db"

BACKUP_DIR = BASE_DIR / "data" / "backups"
BACKUP_PREFIX = "products_"
BACKUP_INTERVAL_SECONDS = 5 * 60

FONT_DIR = BASE_DIR / "static" / "fonts"

APP_USER = os.environ.get("CATERING_USER", "")
APP_PASS = os.environ.get("CATERING_PASS", "")

HOST = "0.0.0.0"
PORT = 5000