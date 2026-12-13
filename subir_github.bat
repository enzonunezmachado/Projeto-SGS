@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ==========================================
echo   SUBINDO ALTERACOES PARA O GITHUB (SGS)
echo ==========================================
echo.

git add .

git diff --cached --quiet
if %errorlevel% equ 0 (
    echo Nenhuma alteracao nova para subir.
    timeout /t 3 >nul
    exit /b 0
)

git commit -m "Sync local SGS - %date% %time:~0,5%"
if %errorlevel% neq 0 goto :erro

echo.
echo Enviando para o GitHub...
git push
if %errorlevel% neq 0 goto :erro

echo.
echo ==========================================
echo   TUDO NO GITHUB! Pode abrir no AI Studio.
echo ==========================================
timeout /t 4 >nul
exit /b 0

:erro
echo.
echo ==========================================
echo   DEU ERRO AO SUBIR!
echo   (Tente rodar puxar_github.bat antes)
echo ==========================================
pause
exit /b 1