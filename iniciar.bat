@echo off
chcp 65001 > nul
title Descargador de Anime Subtitulado en Español

echo =========================================================
echo    Iniciando Descargador de Anime (Sub Español)...
echo =========================================================

if exist "%~dp0.venv\Scripts\python.exe" (
    "%~dp0.venv\Scripts\python.exe" "%~dp0main.py" %*
) else (
    python "%~dp0main.py" %*
)

echo.
echo Presione cualquier tecla para salir...
pause > nul

