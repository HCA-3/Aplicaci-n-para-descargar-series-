@echo off
chcp 65001 > nul
title Anime Downloader Pro (Web UI)

set "ROOT_DIR=%~dp0.."

echo ========================================================
echo    Iniciando Anime Downloader Pro en tu Navegador...
echo ========================================================

if exist "%ROOT_DIR%\.venv\Scripts\python.exe" (
    "%ROOT_DIR%\.venv\Scripts\python.exe" "%ROOT_DIR%\main.py" --web
) else (
    python "%ROOT_DIR%\main.py" --web
)

pause
