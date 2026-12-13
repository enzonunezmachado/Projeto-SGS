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

echo Gerando Combinador Visual Real (preview_combinador.html)...
"%PY_EXE%" gerar_catalogo.py
if errorlevel 1 (
  echo.
  echo [ERRO] Falha ao gerar o combinador. Veja a mensagem acima.
  pause
  exit /b 1
)

echo Abrindo preview_combinador.html no navegador...
start "" "%~dp0preview_combinador.html"
exit /b 0
