@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ==========================================
echo   PUXANDO ATUALIZACOES DO GITHUB (SGS)...
echo ==========================================
echo.

git pull --rebase --autostash
if %errorlevel% neq 0 goto :erro

echo.
echo ==========================================
echo   PROJETO ATUALIZADO COM SUCESSO!
echo ==========================================
timeout /t 4 >nul
exit /b 0

:erro
echo.
echo ==========================================
echo   DEU CONFLITO OU ERRO AO PUXAR!
echo   Tira um print disso aqui pro Antigravity.
echo ==========================================
pause
exit /b 1