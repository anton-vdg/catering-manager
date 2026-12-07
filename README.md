# Catering Manager

Eine browserbasierte Anwendung zur Verwaltung von Catering-Bestellungen,
Produkten und Kunden. Die Daten werden lokal in einer SQLite-Datenbank
gespeichert.

## Funktionen

- Bestellungen für Abholung oder Lieferung erfassen und bearbeiten
- Produkte und Kategorien anzeigen und Produkte verwalten
- Büfetts mit Bestandteilen und Mengen verwalten
- Kunden anlegen, suchen, bearbeiten und löschen
- Kundenvorschläge im Bestellformular anzeigen
- Bestellungen nach Tag anzeigen
- Produktübersichten für Tag, Woche, Monat und Jahr anzeigen
- Bestellungen sowie Tages- und Wochenansichten als PDF öffnen
- Datenbank automatisch sichern und ältere Sicherungen ausdünnen

## Voraussetzungen

- Windows für den Start über `start.bat`
- Python 3 mit `pip` und Unterstützung für virtuelle Umgebungen
- Ein aktueller Webbrowser
- Internetverbindung für die Installation der Python-Pakete
- Die Schriftdateien in `static/fonts/`

Die Python-Abhängigkeiten stehen in `requirements.txt`:

- Flask
- ReportLab
- Waitress

SQLite wird über die Python-Standardbibliothek verwendet und benötigt
keinen separaten Datenbankserver.

## Start unter Windows

1. Python installieren und beim Installieren die Option
   **„Add python.exe to PATH“** auswählen.
2. In `start.bat` einen eigenen Benutzernamen und ein starkes Passwort
   für `CATERING_USER` und `CATERING_PASS` eintragen.
3. `start.bat` per Doppelklick ausführen.
4. Die Anwendung öffnet normalerweise automatisch den Browser.
   Falls nicht, diese Adresse aufrufen:

   `http://127.0.0.1:5000`

5. Im Browserdialog mit den konfigurierten Zugangsdaten anmelden.

Beim ersten Start legt die Batch-Datei die virtuelle Umgebung `.venv/`
an. Bei jedem Start prüft sie die Pakete aus `requirements.txt` und
führt anschließend `app.py` aus.

Das Konsolenfenster muss während der Nutzung geöffnet bleiben. Zum
Beenden dort **Strg+C** drücken oder das Fenster schließen. Das
Schließen des Browsers allein beendet den Server nicht.

## Manueller Start unter Windows

Im Projektordner eine Eingabeaufforderung öffnen und beim ersten Mal
die Umgebung einrichten:

```bat
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Danach Zugangsdaten setzen und die Anwendung starten:

```bat
set "CATERING_USER=DEIN_BENUTZERNAME"
set "CATERING_PASS=DEIN_STARKES_PASSWORT"
.venv\Scripts\python.exe app.py
```

Die Platzhalter durch eigene Werte ersetzen. Die gesetzten Werte gelten
für dieses Konsolenfenster. `start.bat` verwendet dagegen die Werte,
die dort selbst eingetragen sind.

## Anmeldung und Sicherheit

Die App verwendet **HTTP Basic Authentication**. Die Zugangsdaten
werden vor dem Start über die Umgebungsvariablen `CATERING_USER` und
`CATERING_PASS` eingelesen.

**Achtung:** Ist `CATERING_PASS` leer oder nicht gesetzt, ist der
Zugangsschutz deaktiviert.

In `start.bat` stehen die Zugangsdaten im Klartext. Die Datei deshalb
nur berechtigten Personen zugänglich machen und nicht mit echten
Passwörtern veröffentlichen.

Die App lauscht standardmäßig auf `0.0.0.0`, Port `5000` und kann
dadurch über Netzwerkadapter erreichbar sein. **HTTP verschlüsselt
weder Zugangsdaten noch Kundendaten.** Die Anwendung nicht direkt ins
Internet freigeben. Für den Netzwerkzugriff eine geeignete
verschlüsselte Verbindung und Zugriffsbeschränkungen einrichten.

Soll die App nur auf dem ausführenden Rechner erreichbar sein, kann
in `scripts/config.py` der Host auf `127.0.0.1` gesetzt werden:

```python
HOST = "127.0.0.1"
```

Nach Änderungen an den Einstellungen die App neu starten.

## Zugriff über das lokale Netzwerk

Die Konsole zeigt beim Start eine lokale Adresse und eine WLAN-Adresse
an. Die WLAN-Adresse kann auf einem anderen Gerät im gleichen Netzwerk
verwendet werden, sofern Netzwerk und Firewall den Zugriff erlauben.

Wenn keine Netzwerkadresse ermittelt werden kann, wird stattdessen
`127.0.0.1` angezeigt. Diese Adresse funktioniert nur auf dem Rechner,
auf dem die App läuft.

## Datenbank und Startdaten

Die Datenbank liegt unter `data/products.db`. Falls der Ordner oder
die Datei noch nicht existieren, werden sie beim Start angelegt.

Bei jedem App-Start führt `scripts/database.py` diese Dateien aus:

- `db/schema.sql`: Tabellen und Indizes
- `db/produktliste.sql`: Kategorien, Produkte und Büfett-Startdaten

Die Produktliste enthält Startpreise aus der Preisliste 2026. **Preise,
Steuersätze und Büfettbestandteile vor dem Einsatz fachlich prüfen.**

### Wichtig bei Änderungen an Startdaten

Die Startdaten werden nicht nur beim allerersten Start verarbeitet:

- Startprodukte werden anhand ihres Namens eingefügt. Wird ein
  solches Produkt umbenannt, kann der ursprüngliche Name beim nächsten
  Start wieder als neues Produkt eingefügt werden.
- Für das vorgegebene Fingerfood-Büfett können Standard-Personenzahl
  und Bestandteile beim Start erneut gesetzt werden, wenn sie entfernt
  wurden beziehungsweise keine Bestandteile vorhanden sind.
- `schema.sql` legt fehlende Tabellen an, aktualisiert aber keine
  bereits vorhandenen Tabellen. Für spätere Schemaänderungen sind
  gegebenenfalls Migrationen nötig.

Preise werden in Cent gespeichert. Bei einer Bestellung wird der
aktuelle Einzelpreis in die Bestellposition übernommen.

## Backups

Die Anwendung sichert die Datenbank nach `data/backups/`.

- Beim App-Start wird vorsorglich eine Sicherung erstellt.
- Danach prüft die App ungefähr alle fünf Minuten auf Änderungen.
  Die Dauer der Sicherung kommt zur Wartezeit hinzu.
- Bei Änderungen oder fehlenden Sicherungen wird ein neues Backup
  erstellt.
- SQLite erstellt eine konsistente Kopie. Anschließend prüft die App
  deren technische Integrität.
- Meldungen und Fehler erscheinen im Konsolenfenster.

Die Sicherung läuft nur, solange die App läuft. Bei einem Fehler kann
nicht garantiert werden, dass nach fünf Minuten ein neues Backup
vorliegt.

### Dateiname

Ein Backup heißt beispielsweise:

`products_2026-12-07_09-15-30-123456.db`

Der Name enthält Datum, Uhrzeit und Mikrosekunden. Die fertige Datei
endet auf `.db`.

### Aufbewahrung

Die App bereinigt Dateien im Backup-Ordner, deren Namen mit
`products_` beginnen und auf `.db` enden:

- Bis 24 Stunden: alle Sicherungen
- Über 24 Stunden bis 7 Tage: die neueste Sicherung pro Stunde
- Über 7 Tage bis 30 Tage: die neueste Sicherung pro Tag
- Älter als 30 Tage: Löschung

Die neueste vorhandene Sicherung bleibt unabhängig vom Alter erhalten.
Für das Alter wird das Änderungsdatum der Datei verwendet.

**Achtung:** Die Sicherungen sind vollständige Datenbankkopien und
benötigen entsprechend Speicherplatz. Keine anderen Dateien mit
passendem Namen in diesem Ordner ablegen.

Der Backup-Ordner liegt auf demselben Gerät wie die Datenbank und
schützt daher nicht vor dessen Ausfall. Sicherungen zusätzlich auf
einem anderen Gerät oder Speichermedium aufbewahren und die
Wiederherstellung regelmäßig testen.

## Backup wiederherstellen

**Dabei wird die gesamte Datenbank auf den Stand des Backups
zurückgesetzt. Spätere Änderungen sind darin nicht enthalten.**

1. Die App vollständig beenden. Sicherstellen, dass kein anderer
   Prozess auf die Datenbank zugreift.
2. Die aktuelle `data/products.db` zur Sicherheit in einen separaten
   Ordner verschieben. Falls vorhanden, auch `products.db-wal`,
   `products.db-shm` und `products.db-journal` dort aufbewahren.
3. Ein passendes Backup aus `data/backups/` auswählen. Bei einem
   Bedienfehler eines von **vor dem Fehler** wählen.
4. Das Backup **kopieren** – das Original im Backup-Ordner behalten.
5. Die Kopie im Ordner `data/` als `products.db` speichern.
6. App starten und Produkte, Kunden und Bestellungen prüfen.

Beim Neustart werden auch die oben beschriebenen Startdaten erneut
eingespielt. Die App stellt Backups nicht automatisch wieder her.

## Projektaufbau

- `app.py`: startet die Anwendung, Waitress und den Backup-Thread
- `start.bat`: richtet unter Windows die Umgebung ein und startet die App
- `requirements.txt`: Python-Abhängigkeiten
- `scripts/`: Anwendung und gemeinsame Module
  - `config.py`: Pfade und Einstellungen
  - `database.py`: SQLite-Verbindung und Initialisierung
  - `backups.py`: Sicherungen und Aufbewahrung
  - `auth.py`: Zugangsschutz
  - `helpers.py`: Preis- und Datumsfunktionen
  - `pdfs.py`: PDF-Schriften und PDF-Erstellung
  - `routes/`: Routen für Startseite, Produkte, Kunden,
    Bestellungen und Auswertungen
- `db/`: SQL-Dateien für Schema und Startdaten
- `templates/`: HTML-Vorlagen
- `static/`: CSS, JavaScript, Schriften und Icon
- `data/`: zur Laufzeit angelegte Datenbank und Backups

`__pycache__/` und `.venv/` werden automatisch erzeugt und sind keine
Projekt-Quelldateien.

## Häufige Probleme

### Es erscheint kein Anmeldedialog

Prüfen, ob `CATERING_PASS` vor dem Start gesetzt ist. Bei Verwendung
von `start.bat` stehen die Werte in dieser Datei. Danach den Server
neu starten und gegebenenfalls ein privates Browserfenster verwenden.

### Die App startet nicht

Die Fehlermeldung im Konsolenfenster prüfen. Mögliche Ursachen:

- Python oder ein Paket fehlt.
- Die Installation der Abhängigkeiten ist fehlgeschlagen.
- Port `5000` wird bereits verwendet.
- Eine SQL-Datei oder eine benötigte Schriftdatei fehlt.
- Die Datenbank ist nicht beschreibbar.

### Ein anderes Gerät erreicht die App nicht

Prüfen, ob der Server läuft, die angezeigte Netzwerkadresse verwendet
wird und die Firewall den Zugriff zulässt. `127.0.0.1` funktioniert
nur auf dem Serverrechner selbst.

### Das Backup ist nicht aktuell

Prüfen, ob die App läuft und im Konsolenfenster ein Backup-Fehler
angezeigt wird. Auch freien Speicherplatz und Schreibrechte für
`data/backups/` prüfen.

## Hinweis zu Schriftdateien

Die Anwendung verwendet Comic Sans MS für PDFs. Vor einer
Weitergabe des Projekts prüfen, ob die Schriftdateien unter
`static/fonts/` mitverteilt werden dürfen.