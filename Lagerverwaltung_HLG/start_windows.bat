@echo off
setlocal
cd /d "%~dp0"
title HLG Lagerverwaltung

echo ================================================
echo   HLG Lagerverwaltung - Start
echo ================================================
echo.
set "PYTHON_CMD="
where python >nul 2>nul && set "PYTHON_CMD=python"
if not defined PYTHON_CMD (where python3 >nul 2>nul && set "PYTHON_CMD=python3")
if not defined PYTHON_CMD (where py >nul 2>nul && set "PYTHON_CMD=py")
if not defined PYTHON_CMD (
 echo [FEHLER] Python wurde nicht gefunden.
 pause
 exit /b 1
)
echo [OK] Python gefunden: %PYTHON_CMD%
if not exist ".venv\Scripts\python.exe" (
 echo [1/3] Virtuelle Umgebung wird erstellt ...
 %PYTHON_CMD% -m venv .venv || goto :error
)
echo [2/3] Abhaengigkeiten werden installiert ...
".venv\Scripts\python.exe" -m pip install -q --upgrade pip
".venv\Scripts\python.exe" -m pip install -q -r backend\requirements.txt || goto :error

echo [3/3] Lagerverwaltung startet ...
start "HLG Server" /b ".venv\Scripts\python.exe" -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
echo Warte auf Server ...
:waitserver
powershell -NoProfile -Command "try { $r=Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:8000/' -TimeoutSec 1; exit 0 } catch { exit 1 }" >nul 2>nul
if errorlevel 1 (
 timeout /t 1 /nobreak >nul
 goto :waitserver
)
echo [OK] Server bereit. Browser wird geoeffnet.
start "" "http://127.0.0.1:8000"
echo.
echo Lagerverwaltung laeuft. Dieses Fenster bitte offen lassen.
echo Zum Beenden STRG+C druecken oder Fenster schliessen.
:keepalive
timeout /t 3600 /nobreak >nul
goto :keepalive
:error
echo [FEHLER] Einrichtung fehlgeschlagen.
pause
