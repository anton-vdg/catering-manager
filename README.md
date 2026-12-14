# Catering Manager

Browserbasierte Anwendung zur Verwaltung von Catering-Bestellungen,
Produkten, Kategorien und Kunden. Die Daten werden lokal in SQLite
gespeichert und lassen sich auch über das lokale WLAN (z. B. am Tablet
in der Küche) nutzen.

## Funktionen

- **Bestellungen erfassen:** Abholung und Lieferung, Uhrzeit-Bereich
  (z. B. `17:00–17:30 Uhr`), Kundenvorschläge, Live-Summen (inkl.
  MwSt.-Anzeige) und Direkt-Links zum PDF nach dem Speichern
- **Zentrale Übersicht (`Bestellungen`):** Ansichten für *Tag*,
  *Woche* (ab heute oder ganze Woche), *Monat* und *Jahr*,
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

## Betrieb auf dem Ziel-PC (ohne Python oder Git)

### Ersteinrichtung auf dem Ziel-PC

1. Einen Ordner anlegen (z. B. `C:\Catering Manager\`).
2. Vom neuesten [GitHub Release](https://github.com/anton-vdg/catering-manager/releases)
   diese Dateien in den Ordner legen:
   - `Catering-Manager.exe`
   - `Update.bat`
   - optional `zugang.beispiel.txt` → umbenennen in `zugang.txt`
3. Optional in `zugang.txt` Benutzername und Passwort eintragen
   (leeres Passwort = ohne Anmeldung).
4. `Catering-Manager.exe` starten (eine Desktop-Verknüpfung lässt sich
   per Rechtsklick auf die `.exe` anlegen).

- **Am Rechner:** `http://127.0.0.1:5000`
- **Im WLAN:** Die genaue Adresse (`http://<IP>:5000`) wird beim Start
  im Konsolenfenster angezeigt.

Das Konsolenfenster muss während der Nutzung geöffnet bleiben.
Zum Beenden **Strg+C** drücken oder das Fenster schließen.

### Neue Version veröffentlichen (Entwicklungs-PC → GitHub)

Änderungen committen, pushen und ein Versions-Tag setzen:

```bat
git tag v1.1.0
git push origin v1.1.0
```

GitHub Actions (`.github/workflows/release.yml`) baut daraufhin
automatisch eine neue `Catering-Manager.exe` und veröffentlicht sie als
GitHub Release. *(Alternativ lässt sich die EXE lokal jederzeit mit
`build_exe.bat` unter `dist\Catering-Manager.exe` erzeugen.)*

### Update auf dem Ziel-PC (1 Klick)

1. Laufenden Catering Manager schließen.
2. `Update.bat` ausführen.

`Update.bat` lädt automatisch die neueste `Catering-Manager.exe` von
GitHub herunter und ersetzt nur die `.exe`. Deine Datenbank (`data\`)
und `zugang.txt` bleiben vollständig erhalten.

*(Falls das GitHub-Repository privat ist, einmalig ein GitHub Personal
Access Token mit Lesezugriff auf Releases als `GITHUB_TOKEN=...` in
`zugang.txt` eintragen.)*

### Lokal während der Entwicklung starten

```bat
.venv\Scripts\python.exe app.py
```

## Datenbank und Backups

- **Datenbank:** `data/products.db` (SQLite im WAL-Modus, direkt neben
  `Catering-Manager.exe` bzw. im Projektordner)
- **Backups:** `data/backups/`
- Beim Start wird ein Backup erstellt, danach bei Änderungen ungefähr
  alle fünf Minuten (inkl. `PRAGMA integrity_check`).

Aufbewahrung: alle Backups der letzten 24 Stunden, danach jeweils eines
pro Stunde bis sieben Tage und eines pro Tag bis 30 Tage. Das neueste
Backup bleibt immer erhalten.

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
- `VERSION` – aktuelle Versionsnummer (wird bei GitHub-Releases automatisch gesetzt)
- `build_exe.bat` – baut lokal eine einzelne `dist\Catering-Manager.exe`
- `Update.bat` – 1-Klick-Updater für den Ziel-PC über GitHub Releases
- `.github/workflows/release.yml` – automatischer Windows-EXE-Build bei Git-Tags (`v*`)
- `scripts/` – Konfiguration, Datenbank, Zugangsschutz, Backups, PDFs
  und Routen
- `db/` – Datenbankschema und Produkt-Startdaten
- `templates/` – HTML-Vorlagen
- `static/` – CSS, JavaScript, Icon und PDF-Schriften
- `data/` – Datenbank und Backups

Beim Start werden Schema und Produkt-Startdaten eingelesen. Preise und
Steuersätze vor dem Einsatz prüfen.
