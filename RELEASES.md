# Releases und Updates erstellen

Diese Anleitung beschreibt, wie du auf dem Entwicklungs-PC eine neue
Version des Catering Managers baust und über GitHub Releases für den
Ziel-PC bereitstellst.

## 1. Neues Release über Git-Tag veröffentlichen (empfohlen)

Der Workflow `.github/workflows/release.yml` baut automatisch eine neue
`Catering-Manager.exe`, sobald ein Versions-Tag mit `v` gepusht wird.

1. Änderungen wie gewohnt committen und pushen:
   ```bat
   git add .
   git commit -m "Kurze Beschreibung der Aenderung"
   git push
   ```
2. Versions-Tag erstellen und zu GitHub pushen:
   ```bat
   git tag v1.0.0
   git push origin v1.0.0
   ```
3. Auf GitHub unter **Actions → Release Windows EXE** startet der Build
   automatisch (dauert ca. 1–2 Minuten).
4. Danach erscheint das fertige Release unter **Releases** mit:
   - `Catering-Manager.exe`
   - `Update.bat`
   - `zugang.beispiel.txt`

Die Tag-Nummer (z. B. `v1.0.0`) wird beim Build automatisch in die Datei
`VERSION` geschrieben und erscheint in der App in der Konsole und im
Footer.

### Versionsnummern-Schema (Semantic Versioning)

- `v1.0.1` – kleine Fehlerbehebungen (Patch)
- `v1.1.0` – neue Funktionen, kompatibel mit bestehenden Daten (Minor)
- `v2.0.0` – größere Umbauten (Major)

> **Hinweis zu Datenbankänderungen:** Sobald die App produktiv läuft,
> sollten neue Spalten oder Tabellen in `db/schema.sql` immer mit einer
> kleinen Migration in `scripts/database.py` ergänzt werden, damit
> bestehende Datenbanken auf dem Ziel-PC nach dem Update problemlos
> weiterlaufen.

## 2. Release manuell über die GitHub-Weboberfläche starten

Falls du kein Tag über die Kommandozeile setzen möchtest:

1. Auf GitHub den Tab **Actions** öffnen.
2. Links **Release Windows EXE** auswählen.
3. Rechts auf **Run workflow** klicken, das gewünschte Tag (z. B.
   `v1.1.0`) eintragen und starten.

## 3. EXE lokal auf dem eigenen PC bauen (ohne GitHub)

Falls du eine Änderung lokal als `.exe` testen möchtest:

```bat
build_exe.bat
```

Die fertige Datei landet unter `dist\Catering-Manager.exe` (zusammen mit
`Update.bat` und einer Vorlage für `zugang.txt`).

## 4. Falls das GitHub-Repository privat ist

Bei einem öffentlichen Repository funktioniert `Update.bat` auf dem
Ziel-PC ohne weitere Einrichtung.

Bei einem **privaten** Repository benötigt `Update.bat` einmalig ein
GitHub Personal Access Token (Fine-grained PAT mit Leserecht auf
*Contents* für dieses Repository):

1. Token in GitHub erstellen (*Settings → Developer settings → Personal
   access tokens → Fine-grained tokens*).
2. Auf dem Ziel-PC in `zugang.txt` eintragen:
   ```txt
   GITHUB_TOKEN=github_pat_...
   ```

## 5. Ein fehlerhaftes Tag neu setzen

Falls du ein Tag vor dem Veröffentlichen korrigieren musst:

```bat
git tag -d v1.0.0
git push origin :refs/tags/v1.0.0
```

Danach (ggf. nach dem Löschen des alten Releases auf GitHub) das Tag
einfach neu erstellen und pushen.
