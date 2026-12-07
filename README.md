# Catering Manager

Browserbasierte Anwendung zur Verwaltung von Catering-Bestellungen,
Produkten und Kunden. Die Daten werden lokal in SQLite gespeichert.

## Funktionen

- Bestellungen für Abholung und Lieferung verwalten
- Produkte, Büfetts und Kunden verwalten
- Tages-, Wochen-, Monats- und Jahresübersichten anzeigen
- Bestellungen und Tages-/Wochenansichten als PDF öffnen
- Datenbank automatisch sichern

## Installation und Start unter Windows

Voraussetzungen: Git, Python 3 und ein Webbrowser.

Repository klonen und Abhängigkeiten installieren:

```bat
git clone https://github.com/anton-vdg/catering-manager.git catering-manager
cd catering-manager
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Vor dem ersten Start in `start.bat` **Benutzername und Passwort ändern**:

```bat
set "CATERING_USER=DEIN_BENUTZERNAME"
set "CATERING_PASS=DEIN_STARKES_PASSWORT"
```

Danach `start.bat` ausführen.

Das Konsolenfenster muss während der Nutzung geöffnet bleiben.
Zum Beenden **Strg+C** drücken oder das Fenster schließen.

## Datenbank und Backups

- **Datenbank:** `data/products.db`
- **Backups:** `data/backups/`
- Beim Start wird ein Backup erstellt, danach bei Änderungen
  ungefähr alle fünf Minuten.

Aufbewahrung: alle Backups der letzten 24 Stunden, danach jeweils
eines pro Stunde bis sieben Tage und eines pro Tag bis 30 Tage.
Das neueste Backup bleibt immer erhalten.

Backups zusätzlich auf einem anderen Gerät aufbewahren.

### Wiederherstellen

1. App vollständig beenden und aktuelle `products.db` separat sichern.
2. Ein passendes Backup aus `data/backups/` kopieren.
3. Die Kopie als `data/products.db` speichern.
4. App neu starten und die Daten prüfen.

Änderungen nach dem Sicherungszeitpunkt sind nicht im Backup enthalten.

## Projektstruktur

- `app.py` – Start der Anwendung
- `scripts/` – Konfiguration, Datenbank, Backups, PDFs und Routen
- `db/` – Datenbankschema und Produkt-Startdaten
- `templates/` – HTML-Vorlagen
- `static/` – CSS, JavaScript und Schriften
- `data/` – Datenbank und Backups

Beim Start werden Schema und Produkt-Startdaten erneut eingelesen.
Preise und Steuersätze vor dem Einsatz prüfen.