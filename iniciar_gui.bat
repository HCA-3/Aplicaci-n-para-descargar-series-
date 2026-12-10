@echo off
chcp 65001 > nul
title Anime Downloader (Ventana)

if exist "%~dp0.venv\Scripts\pythonw.exe" (
    start "" "%~dp0.venv\Scripts\pythonw.exe" "%~dp0gui.py"
) else if exist "%~dp0.venv\Scripts\python.exe" (
    start "" "%~dp0.venv\Scripts\python.exe" "%~dp0gui.py"
) else (
    start "" python "%~dp0gui.py"
)
exit

