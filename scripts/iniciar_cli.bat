@echo off
chcp 65001 > nul
title Anime Downloader Pro (Consola)

set "ROOT_DIR=%~dp0.."

echo =========================================================
echo    Iniciando Anime Downloader Pro (Modo Consola)...
echo =========================================================

if exist "%ROOT_DIR%\.venv\Scripts\python.exe" (
    "%ROOT_DIR%\.venv\Scripts\python.exe" "%ROOT_DIR%\main.py" --cli
) else (
    python "%ROOT_DIR%\main.py" --cli
)

echo.
echo Presione cualquier tecla para salir...
pause > nul
