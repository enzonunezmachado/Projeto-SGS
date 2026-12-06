@echo off
setlocal
cd /d "%~dp0"

set "PY_EXE=python"
if exist ".venv\Scripts\activate.bat" (
  call ".venv\Scripts\activate.bat"
  if exist ".venv\Scripts\python.exe" set "PY_EXE=.venv\Scripts\python.exe"
) else if exist "venv\Scripts\activate.bat" (
  call "venv\Scripts\activate.bat"
  if exist "venv\Scripts\python.exe" set "PY_EXE=.venv\Scripts\python.exe"
)

echo Iniciando Painel SGS em http://127.0.0.1:8000 ...
start "Painel SGS - Servidor" /min "%PY_EXE%" -m uvicorn painel_web.app:app --host 0.0.0.0 --port 8000 --reload

timeout /t 2 /nobreak >nul

set "URL=http://127.0.0.1:8000"
set "EDGE_BIN="
if exist "%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe" set "EDGE_BIN=%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"
if not defined EDGE_BIN if exist "%ProgramFiles%\Microsoft\Edge\Application\msedge.exe" set "EDGE_BIN=%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"
if not defined EDGE_BIN (
  for /f "delims=" %%I in ('where msedge 2^>nul') do if not defined EDGE_BIN set "EDGE_BIN=%%I"
)

if defined EDGE_BIN (
  start "" "%EDGE_BIN%" --app=%URL%
  exit /b 0
)

set "CHROME_BIN="
if exist "%ProgramFiles%\Google\Chrome\Application\chrome.exe" set "CHROME_BIN=%ProgramFiles%\Google\Chrome\Application\chrome.exe"
if not defined CHROME_BIN if exist "%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe" set "CHROME_BIN=%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"
if not defined CHROME_BIN if exist "%LocalAppData%\Google\Chrome\Application\chrome.exe" set "CHROME_BIN=%LocalAppData%\Google\Chrome\Application\chrome.exe"
if not defined CHROME_BIN (
  for /f "delims=" %%I in ('where chrome 2^>nul') do if not defined CHROME_BIN set "CHROME_BIN=%%I"
)

if defined CHROME_BIN (
  start "" "%CHROME_BIN%" --app=%URL%
  exit /b 0
)

start "" "%URL%"
exit /b 0
