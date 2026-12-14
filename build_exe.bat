@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title Catering Manager - EXE erstellen

rem --- Pruefen, ob die App gerade laeuft ---
tasklist /FI "IMAGENAME eq Catering-Manager.exe" 2>nul | find /I "Catering-Manager.exe" >nul
if not errorlevel 1 (
    echo.
    echo Catering-Manager.exe laeuft gerade. Bitte zuerst schliessen und erneut starten.
    echo.
    pause
    exit /b 1
)

rem --- Python-Umgebung sicherstellen ---
if not exist ".venv\Scripts\python.exe" (
    echo Python-Umgebung wird eingerichtet ...
    py -3 -m venv .venv 2>nul || python -m venv .venv
    if not exist ".venv\Scripts\python.exe" (
        echo.
        echo Python wurde nicht gefunden. Bitte von python.org installieren.
        pause
        exit /b 1
    )
)

echo Pakete und PyInstaller werden geprueft ...
".venv\Scripts\python.exe" -m pip install -q --disable-pip-version-check -r requirements.txt pyinstaller
if errorlevel 1 (
    echo Installation fehlgeschlagen. Internetverbindung pruefen.
    pause
    exit /b 1
)

echo.
echo Catering-Manager.exe wird als einzelne Datei gebaut ...
".venv\Scripts\python.exe" -m PyInstaller ^
    --onefile ^
    --noconfirm ^
    --clean ^
    --name "Catering-Manager" ^
    --icon "static\icon.ico" ^
    --add-data "templates;templates" ^
    --add-data "static;static" ^
    --add-data "db;db" ^
    --add-data "VERSION;." ^
    app.py

if errorlevel 1 (
    echo.
    echo Build fehlgeschlagen.
    pause
    exit /b 1
)

rem --- Update.bat und Vorlage zugang.txt neben der EXE bereitstellen ---
if exist "Update.bat" copy /y "Update.bat" "dist\Update.bat" >nul

if not exist "dist\zugang.txt" (
    (
        echo # Zugangsdaten fuer den Catering Manager
        echo # Passwort leer lassen, um ohne Anmeldung zu starten.
        echo BENUTZER=admin
        echo PASSWORT=
        echo # Nur noetig, falls das GitHub-Repository privat ist:
        echo # GITHUB_TOKEN=
    ) > "dist\zugang.txt"
)

echo.
echo Fertig! Die fertige Datei liegt unter:
echo   dist\Catering-Manager.exe
echo.
echo Fuer den Ziel-PC: Catering-Manager.exe, Update.bat und zugang.txt
echo in einen Ordner kopieren. Daten landen automatisch in data\.
echo.
pause
