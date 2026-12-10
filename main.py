#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Punto de entrada principal de Anime Downloader Pro.

Uso:
    python main.py          -> Abre la aplicación de escritorio (Tkinter) [por defecto]
    python main.py --gui    -> Abre la aplicación de escritorio (Tkinter)
    python main.py --cli    -> Abre la interfaz de consola interactiva (Rich)
    python main.py --web    -> Inicia la interfaz web local (Flask)
"""

import argparse
import sys
from pathlib import Path

# Garantiza que el paquete en src/ sea importable sin instalación editable previa
SRC_DIR = Path(__file__).resolve().parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        prog="anime-downloader",
        description="Anime Downloader Pro — Aplicación de escritorio con Agente IA.",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--gui", action="store_true", help="Iniciar interfaz gráfica de escritorio (por defecto)")
    mode.add_argument("--cli", "--consola", dest="cli", action="store_true", help="Iniciar modo consola interactiva")
    mode.add_argument("--web", action="store_true", help="Iniciar interfaz web local en http://127.0.0.1:5000")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)

    if args.cli:
        from anime_downloader.ui.cli import main as run_cli
        try:
            run_cli()
        except KeyboardInterrupt:
            sys.exit(0)
    elif args.web:
        from anime_downloader.ui.web import main as run_web
        run_web()
    else:
        from anime_downloader.ui.desktop import main as run_desktop
        run_desktop()


if __name__ == "__main__":
    main()
