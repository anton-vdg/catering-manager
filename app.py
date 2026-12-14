"""
Catering Manager – Startdatei.

Starten:
    python app.py

Die eigentliche Anwendung liegt im Paket catering/.
"""

import socket
import threading
import webbrowser

from waitress import serve

from catering import create_app
from catering.backups import backup_loop
from catering.config import APP_VERSION, HOST, PORT
from catering.database import init_db

def wlan_ip():
    """Ermittelt die lokale Netzwerkadresse dieses Rechners."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        try:
            sock.connect(("8.8.8.8", 80))
            return sock.getsockname()[0]
        except OSError:
            return "127.0.0.1"


def main():
    """Bereitet die Datenbank vor und startet die Anwendung."""
    init_db()
    app = create_app()

    # Der Backup-Thread wird nur beim tatsächlichen Start gestartet,
    # nicht beim bloßen Import eines Moduls.
    threading.Thread(
        target=backup_loop,
        daemon=True,
        name="database-backups",
    ).start()

    lokal_url = f"http://127.0.0.1:{PORT}"

    print(f"Catering Manager {APP_VERSION}")
    print(f"Am Rechner:   {lokal_url}")
    print(f"Im WLAN:      http://{wlan_ip()}:{PORT}")

    threading.Timer(
        1.5,
        lambda: webbrowser.open(lokal_url),
    ).start()

    serve(app, host=HOST, port=PORT)


if __name__ == "__main__":
    main()