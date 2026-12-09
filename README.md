# Catering Manager

Browserbasierte Anwendung zur Verwaltung von Catering-Bestellungen,
Produkten, Kategorien und Kunden. Die Daten werden lokal in SQLite
gespeichert und lassen sich auch über das lokale WLAN (z. B. am Tablet
in der Küche) nutzen.

## Funktionen

- **Bestellungen erfassen:** Abholung und Lieferung, Kundenvorschläge,
  Live-Summen (inkl. MwSt.-Anzeige) und Direkt-Links zum PDF nach dem
  Speichern
- **Zentrale Übersicht (`Bestellungen`):** Ansichten für *Kommende*,
  *Tag*, *Woche* (ab heute oder ganze Woche), *Monat* und *Jahr*,
  Bestellsuche nach Name, Telefon, Adresse oder Nummer sowie Umschalter
  zwischen Bestellkarten und Küchen-Produktliste
- **Bearbeiten & Duplizieren:** Bestellungen anpassen (mit Live-Summen)
  oder mit einem Klick für Stammkunden duplizieren
- **Produkte, Kategorien & Büfetts:** Produkte suchen, filtern und
  pflegen, Kategorien anlegen/umbenennen/sortieren (↑/↓) und Büfetts mit
  automatisch skalierenden Bestandteilen zusammenstellen
- **Kundenstamm:** Kunden verwalten, beim Bestellen automatisch
  vorschlagen lassen und mit einem Klick alle Bestellungen eines Kunden
  anzeigen
- **PDF-Export:** Bestellzettel (A5) sowie Tages- und Wochen-Küchenlisten
  (A4) direkt im Browser öffnen und drucken
- **Automatische Backups:** Konsistente SQLite-Sicherungen mit
  Integritätsprüfung im Hintergrund

## Windows-Anwendung bauen und nutzen

### 1. Anwendung bauen (einmalig bzw. nach Änderungen)

Voraussetzungen auf dem Entwicklungsrechner: Python 3.

`build_exe.bat` ausführen. Das Skript richtet bei Bedarf `.venv` ein,
installiert die Pakete und erzeugt den fertigen Ordner:

```text
dist\Catering Manager\
```

### 2. Auf dem Ziel-PC starten (ohne Python oder Git)

1. Den Ordner `dist\Catering Manager\` auf den gewünschten PC kopieren.
2. Optional in `zugang.txt` neben der `Catering Manager.exe` Benutzername
   und Passwort eintragen (leeres Passwort = ohne Anmeldung).
3. `Catering Manager.exe` starten (eine Desktop-Verknüpfung lässt sich
   direkt per Rechtsklick auf die `.exe` anlegen).

- **Am Rechner:** `http://127.0.0.1:5000`
- **Im WLAN:** Die genaue Adresse (`http://<IP>:5000`) wird beim Start
  im Konsolenfenster angezeigt.

Das Konsolenfenster muss während der Nutzung geöffnet bleiben.
Zum Beenden **Strg+C** drücken oder das Fenster schließen.

### Lokal während der Entwicklung starten

```bat
.venv\Scripts\python.exe app.py
```

## Datenbank und Backups

- **Datenbank:** `data/products.db` (SQLite im WAL-Modus, direkt neben
  der `Catering Manager.exe` bzw. im Projektordner)
- **Backups:** `data/backups/`
- Beim Start wird ein Backup erstellt, danach bei Änderungen ungefähr
  alle fünf Minuten (inkl. `PRAGMA integrity_check`).

Aufbewahrung: alle Backups der letzten 24 Stunden, danach jeweils eines
pro Stunde bis sieben Tage und eines pro Tag bis 30 Tage. Das neueste
Backup bleibt immer erhalten.

Bei Updates der `.exe` bleibt der Ordner `data\` einfach erhalten.
Backups zusätzlich regelmäßig auf einem anderen Gerät oder USB-Stick
aufbewahren.

### Wiederherstellen

1. App vollständig beenden und die aktuelle `data/products.db` separat
   sichern.
2. Falls vorhanden, `data/products.db-wal` und `data/products.db-shm`
   entfernen.
3. Ein passendes Backup aus `data/backups/` kopieren und als
   `data/products.db` speichern.
4. App neu starten und die Daten prüfen.

Änderungen nach dem Sicherungszeitpunkt sind nicht im Backup enthalten.

## Projektstruktur

- `app.py` – Start der Anwendung (Waitress-Server und Backup-Thread)
- `build_exe.bat` – baut den eigenständigen Windows-Ordner unter `dist\Catering Manager\`
- `scripts/` – Konfiguration, Datenbank, Zugangsschutz, Backups, PDFs
  und Routen
- `db/` – Datenbankschema und Produkt-Startdaten
- `templates/` – HTML-Vorlagen
- `static/` – CSS, JavaScript, Icon und PDF-Schriften
- `data/` – Datenbank und Backups

Beim Start werden Schema, eventuelle Datenbank-Migrationen und
Produkt-Startdaten eingelesen. Preise und Steuersätze vor dem Einsatz
prüfen.
