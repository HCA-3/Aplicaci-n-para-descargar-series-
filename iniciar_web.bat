@echo off
chcp 65001 > nul
title Anime Downloader Pro (Web UI)

echo ========================================================
echo    Iniciando Anime Downloader Pro en tu Navegador...
echo ========================================================

if exist "%~dp0.venv\Scripts\python.exe" (
    "%~dp0.venv\Scripts\python.exe" "%~dp0web_gui.py"
) else (
    python "%~dp0web_gui.py"
)

pause

