@echo off
cd /d "%~dp0"
title Catering Manager – EXE erstellen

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
echo Catering Manager wird als Ordner-Anwendung gebaut ...
".venv\Scripts\python.exe" -m PyInstaller ^
    --onedir ^
    --noconfirm ^
    --clean ^
    --name "Catering Manager" ^
    --icon "static\icon.ico" ^
    --add-data "templates;templates" ^
    --add-data "static;static" ^
    --add-data "db;db" ^
    app.py

if errorlevel 1 (
    echo.
    echo Build fehlgeschlagen.
    pause
    exit /b 1
)

rem --- Vorlage fuer zugang.txt neben der EXE anlegen ---
if not exist "dist\Catering Manager\zugang.txt" (
    (
        echo # Zugangsdaten fuer den Catering Manager
        echo # Passwort leer lassen, um ohne Anmeldung zu starten.
        echo BENUTZER=admin
        echo PASSWORT=
    ) > "dist\Catering Manager\zugang.txt"
)

echo.
echo Fertig! Der einsatzbereite Ordner liegt unter:
echo   dist\Catering Manager\
echo.
echo Dort einfach "Catering Manager.exe" starten.
echo Zugangsdaten koennen in "zugang.txt" angepasst werden.
echo.
pause
