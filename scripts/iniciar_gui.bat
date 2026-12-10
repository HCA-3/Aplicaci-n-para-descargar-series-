@echo off
chcp 65001 > nul
title Anime Downloader Pro (Escritorio)

set "ROOT_DIR=%~dp0.."

if exist "%ROOT_DIR%\.venv\Scripts\pythonw.exe" (
    start "" "%ROOT_DIR%\.venv\Scripts\pythonw.exe" "%ROOT_DIR%\main.py" --gui
) else if exist "%ROOT_DIR%\.venv\Scripts\python.exe" (
    start "" "%ROOT_DIR%\.venv\Scripts\python.exe" "%ROOT_DIR%\main.py" --gui
) else (
    start "" python "%ROOT_DIR%\main.py" --gui
)
exit
