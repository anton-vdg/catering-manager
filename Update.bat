@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title Catering Manager - Update

set "UPDATER_SCRIPT=%~f0"
set "UPDATER_DIR=%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$code = ((Get-Content -LiteralPath $env:UPDATER_SCRIPT -Raw -Encoding UTF8) -split ('#__PS_' + 'START__'), 2)[1]; & ([scriptblock]::Create($code))"
set "ERR=%ERRORLEVEL%"
echo.
pause
exit /b %ERR%

#__PS_START__
$ErrorActionPreference = "Stop"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$Repo = "anton-vdg/catering-manager"
$AssetName = "Catering-Manager.exe"
$WorkDir = $env:UPDATER_DIR.TrimEnd('\')
$ExePath = Join-Path $WorkDir $AssetName
$TmpPath = Join-Path $WorkDir "$AssetName.neu"
$VersionFile = Join-Path $WorkDir ".version"
$ZugangFile = Join-Path $WorkDir "zugang.txt"

# 1. Pruefen, ob Catering-Manager.exe gerade laeuft
$running = Get-Process -Name "Catering-Manager" -ErrorAction SilentlyContinue
if ($running) {
    Write-Host ""
    Write-Host "Catering-Manager.exe laeuft gerade." -ForegroundColor Yellow
    Write-Host "Bitte das Programm zuerst schliessen und Update.bat erneut starten."
    exit 1
}

# 2. Optionalen GitHub-Token aus zugang.txt lesen (fuer private Repositories)
$Token = ""
if (Test-Path -LiteralPath $ZugangFile) {
    foreach ($line in (Get-Content -LiteralPath $ZugangFile -Encoding UTF8)) {
        $trimmed = $line.Trim()
        if ($trimmed -match '^(?i)GITHUB_TOKEN\s*=\s*(.+)$') {
            $Token = $Matches[1].Trim().Trim('"').Trim("'")
        }
    }
}

$Headers = @{ "User-Agent" = "Catering-Manager-Updater" }
if ($Token) {
    $Headers["Authorization"] = "Bearer $Token"
}

# 3. Neuestes Release bei GitHub abfragen
Write-Host "Suche nach Updates auf GitHub ($Repo) ..."
$ApiUrl = "https://api.github.com/repos/$Repo/releases/latest"

try {
    $Release = Invoke-RestMethod -Uri $ApiUrl -Headers $Headers -Method Get
} catch {
    $status = ""
    if ($_.Exception.Response) {
        $status = " (HTTP $([int]$_.Exception.Response.StatusCode))"
    }
    Write-Host ""
    Write-Host "Update-Pruefung fehlgeschlagen$status." -ForegroundColor Red
    Write-Host "Hinweise:"
    Write-Host "- Besteht eine Internetverbindung?"
    Write-Host "- Wurde auf GitHub bereits mindestens ein Release veroeffentlicht?"
    Write-Host "- Falls das Repository privat ist: GITHUB_TOKEN=... in zugang.txt eintragen."
    exit 1
}

$LatestTag = $Release.tag_name
$CurrentTag = ""
if (Test-Path -LiteralPath $VersionFile) {
    $CurrentTag = (Get-Content -LiteralPath $VersionFile -Raw -Encoding UTF8).Trim()
}

if ($CurrentTag -and ($CurrentTag -eq $LatestTag) -and (Test-Path -LiteralPath $ExePath)) {
    Write-Host ""
    Write-Host "Du hast bereits die neueste Version ($LatestTag)." -ForegroundColor Green
    exit 0
}

$Asset = $Release.assets | Where-Object { $_.name -eq $AssetName } | Select-Object -First 1
if (-not $Asset) {
    Write-Host ""
    Write-Host "Release $LatestTag enthaelt keine Datei '$AssetName'." -ForegroundColor Red
    exit 1
}

Write-Host "Neue Version gefunden: $LatestTag" -ForegroundColor Cyan
if ($CurrentTag) {
    Write-Host "Bisher installiert:    $CurrentTag"
}
Write-Host "Lade $AssetName herunter ..."

# 4. Herunterladen in temporaere Datei
try {
    if ($Token) {
        $DlHeaders = @{
            "User-Agent"    = "Catering-Manager-Updater"
            "Authorization" = "Bearer $Token"
            "Accept"        = "application/octet-stream"
        }
        Invoke-WebRequest -Uri $Asset.url -Headers $DlHeaders -OutFile $TmpPath
    } else {
        Invoke-WebRequest -Uri $Asset.browser_download_url -Headers $Headers -OutFile $TmpPath
    }

    # Pruefen, ob gueltige Windows-EXE (> 1 MB und MZ-Header)
    $fileInfo = Get-Item -LiteralPath $TmpPath
    if ($fileInfo.Length -lt 1000000) {
        throw "Heruntergeladene Datei ist unerwartet klein ($($fileInfo.Length) Bytes)."
    }

    $bytes = [System.IO.File]::ReadAllBytes($TmpPath)
    if ($bytes[0] -ne 0x4D -or $bytes[1] -ne 0x5A) {
        throw "Heruntergeladene Datei ist keine gueltige Windows-Anwendung."
    }

    Move-Item -LiteralPath $TmpPath -Destination $ExePath -Force
    Set-Content -LiteralPath $VersionFile -Value $LatestTag -Encoding UTF8 -NoNewline
} catch {
    if (Test-Path -LiteralPath $TmpPath) {
        Remove-Item -LiteralPath $TmpPath -Force -ErrorAction SilentlyContinue
    }
    Write-Host ""
    Write-Host "Download oder Installation fehlgeschlagen: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}

Write-Host ""
Write-Host "Update auf $LatestTag erfolgreich abgeschlossen!" -ForegroundColor Green
Write-Host "Deine Datenbank (data\) und zugang.txt wurden nicht veraendert."
exit 0
