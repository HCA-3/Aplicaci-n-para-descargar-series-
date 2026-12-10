#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AnimeDownloader Pro - Versión Consola Interactiva & Lanzador Unificado.
Permite descargar por género o por nombre, con selección de carpeta personalizada,
temporadas completas, películas y organización automática en subcarpetas.
"""

import os
import sys
import time
import subprocess
from rich import box
from rich.align import Align
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.prompt import Prompt, IntPrompt, Confirm

from scrapers import UnifiedAnimeService, ANIME_GENRES, classify_anime_subfolder
from downloader import download_file, create_progress_bar, sanitize_filename

console = Console()


def print_banner(current_dest):
    console.clear()
    header_grid = Table.grid(expand=True)
    header_grid.add_column(justify="center")
    header_grid.add_row("[bold bright_cyan]🎌 ANIME DOWNLOADER PRO — SUB ESPAÑOL[/bold bright_cyan]")
    header_grid.add_row("[italic bright_green]Descarga por Género • Franquicias Completas • Organización Automática[/italic bright_green]")
    header_grid.add_row(f"[dim]📁 Carpeta destino:[/dim] [cyan]{current_dest}[/cyan]")

    console.print(
        Panel(
            Align.center(header_grid),
            border_style="bright_cyan",
            box=box.DOUBLE_EDGE,
            padding=(1, 4),
        )
    )


def select_genre():
    genres = sorted(list(ANIME_GENRES.keys()))
    table = Table(
        title="[bold yellow]🎭 Catálogo de Géneros Disponibles[/bold yellow]",
        border_style="bright_blue",
        box=box.ROUNDED,
        show_lines=False,
    )
    for _ in range(3):
        table.add_column("#", justify="right", style="bold cyan", width=4)
        table.add_column("Género", style="bold white", width=22)

    rows = (len(genres) + 2) // 3
    for r in range(rows):
        row_cells = []
        for c in range(3):
            idx = r + c * rows
            if idx < len(genres):
                row_cells.extend([str(idx + 1), genres[idx]])
            else:
                row_cells.extend(["", ""])
        table.add_row(*row_cells)

    console.print(table)

    while True:
        choice = IntPrompt.ask(
            f"[bold yellow]Selecciona el número del género deseado (1 a {len(genres)})[/bold yellow]",
            default=1
        )
        if 1 <= choice <= len(genres):
            return genres[choice - 1]
        console.print("[bold red]✗ Número fuera de rango.[/bold red]")


def download_franchise_pipeline(service, franchise_items, dest_dir, base_anime_title, custom_episodes=None):
    safe_franchise = sanitize_filename(base_anime_title)
    franchise_dir = os.path.join(dest_dir, safe_franchise)
    os.makedirs(franchise_dir, exist_ok=True)

    console.print(
        Panel(
            f"[bold green]📁 Carpeta de la serie:[/bold green] [cyan]{os.path.abspath(franchise_dir)}[/cyan]\n"
            f"[bold yellow]📦 Elementos de la franquicia a procesar:[/bold yellow] [white]{len(franchise_items)}[/white]",
            title=f"[bold white]🎌 {base_anime_title}[/bold white]",
            border_style="green",
            box=box.ROUNDED,
        )
    )

    for f_item in franchise_items:
        title = f_item['title']
        item_type = f_item.get('type', 'Anime')
        subfolder = classify_anime_subfolder(title, item_type)
        save_folder = os.path.join(franchise_dir, subfolder)
        os.makedirs(save_folder, exist_ok=True)

        console.print(f"\n[bold magenta]▶ {title}[/bold magenta] [dim]({item_type})[/dim] ➔ [bold cyan]{subfolder}/[/bold cyan]")

        episodes = custom_episodes if (custom_episodes is not None and len(franchise_items) == 1) else service.get_episodes(f_item)
        console.print(f"[dim]   Capítulos a procesar: {len(episodes)}[/dim]")

        for ep_num in episodes:
            safe_title = sanitize_filename(title)
            filename = f"{safe_title} - Cap {ep_num:02d} [Sub Español].mp4"
            dest_file = os.path.join(save_folder, filename)

            if os.path.exists(dest_file) and os.path.getsize(dest_file) > 1024 * 1024:
                console.print(f"   [dim yellow]✓ Ya existe:[/dim yellow] {filename} [dim](omitido)[/dim]")
                continue

            console.print(f"   [cyan]🔎 Obteniendo enlace para:[/cyan] Cap {ep_num:02d}...")
            link_info = service.resolve_download_url(f_item, ep_num)

            if not link_info:
                console.print(f"   [bold red]✗ No se encontró enlace directo para el Cap {ep_num:02d}.[/bold red]")
                continue

            direct_url, server_name, req_headers = link_info
            console.print(f"   [green]⬇ Servidor: [bold]{server_name}[/bold][/green]")

            with create_progress_bar() as progress:
                task_id = progress.add_task("download", filename=filename, total=0)
                ok = download_file(direct_url, dest_file, custom_headers=req_headers, progress=progress, task_id=task_id)

            if ok:
                console.print(f"   [bold green]✔ Guardado:[/bold green] {filename}")
            else:
                console.print(f"   [bold red]✗ Error descargando {filename}.[/bold red]")

            time.sleep(0.4)


def handle_genre_mode(service, current_dest):
    genre_name = select_genre()
    console.print(f"\n[bold green]✔ Género elegido:[/bold green] [bold white]{genre_name}[/bold white]")

    count = IntPrompt.ask("[bold yellow]¿Cuántos animes de este género deseas descargar?[/bold yellow]", default=3)
    include_all = Confirm.ask(
        "[bold cyan]¿Deseas descargar todas las temporadas y películas de cada serie?[/bold cyan]",
        default=True
    )

    with console.status(f"[cyan]Buscando los {count} mejores animes de {genre_name}...[/cyan]", spinner="bouncingBar"):
        genre_code = ANIME_GENRES.get(genre_name, genre_name.lower())
        animes = service.get_by_genre(genre_code, limit=count)

    if not animes:
        console.print("[bold red]✗ No se pudieron recuperar animes para este género.[/bold red]")
        return

    table = Table(
        title=f"[bold green]Animes Encontrados para '{genre_name}'[/bold green]",
        border_style="green",
        box=box.ROUNDED,
    )
    table.add_column("#", justify="center", style="bold cyan", width=5)
    table.add_column("Título de la Serie", style="bold white")
    table.add_column("Fuente", style="magenta", width=12)
    for i, a in enumerate(animes, 1):
        table.add_row(str(i), a['title'], a.get('source', 'TioAnime'))
    console.print(table)

    if not Confirm.ask("[bold yellow]¿Comenzar la descarga organizada ahora?[/bold yellow]", default=True):
        return

    for idx, base_anime in enumerate(animes, 1):
        console.rule(f"[bold yellow]Anime {idx} de {len(animes)}: {base_anime['title']}[/bold yellow]")

        if include_all:
            with console.status("[dim]Detectando todas las temporadas y películas...[/dim]", spinner="dots"):
                franchise_items = service.get_franchise(base_anime['slug'], base_anime['title'])
        else:
            franchise_items = [base_anime]

        download_franchise_pipeline(service, franchise_items, current_dest, base_anime['title'])

    console.print(
        Panel(
            f"[bold green]🎉 ¡Descarga masiva de '{genre_name}' completada con éxito![/bold green]\n"
            f"Archivos guardados en: [cyan]{os.path.abspath(current_dest)}[/cyan]",
            border_style="bright_green",
            box=box.ROUNDED,
        )
    )


def handle_search_mode(service, current_dest):
    query = Prompt.ask("\n[bold cyan]🔍 Escribe el nombre del anime a buscar[/bold cyan]").strip()
    if not query:
        return

    with console.status(f"[cyan]Buscando '{query}'...[/cyan]", spinner="bouncingBar"):
        results = service.search(query)

    if not results:
        console.print(f"[bold red]✗ No se encontraron animes para '{query}'.[/bold red]")
        return

    table = Table(
        title="[bold yellow]Resultados de Búsqueda[/bold yellow]",
        border_style="bright_blue",
        box=box.ROUNDED,
    )
    table.add_column("#", justify="center", style="bold cyan", width=5)
    table.add_column("Título", style="bold white")
    table.add_column("Fuente", style="magenta", width=12)
    for i, a in enumerate(results, 1):
        table.add_row(str(i), a['title'], a.get('source', 'Web'))
    console.print(table)

    choice = IntPrompt.ask(
        f"[bold yellow]Selecciona el anime (1 a {len(results)}, 0 para cancelar)[/bold yellow]",
        default=1
    )
    if choice <= 0 or choice > len(results):
        return

    selected = results[choice - 1]
    include_all = Confirm.ask(
        "[bold cyan]¿Descargar toda la franquicia (todas las temporadas, películas y OVAs)?[/bold cyan]",
        default=False
    )

    if include_all:
        with console.status("[dim]Detectando temporadas y películas...[/dim]", spinner="dots"):
            franchise_items = service.get_franchise(selected['slug'], selected['title'])
        download_franchise_pipeline(service, franchise_items, current_dest, selected['title'])
    else:
        all_eps = service.get_episodes(selected)
        console.print(f"[green]✔ Episodios disponibles:[/green] [bold white]{len(all_eps)}[/bold white] (Cap {all_eps[0]} al {all_eps[-1]})")
        ep_choice = Prompt.ask(
            "[bold yellow]¿Qué capítulos deseas bajar?[/bold yellow] [dim](Todos, Ultimo, 1, 1-12)[/dim]",
            default="Todos"
        ).strip().lower()

        if ep_choice in ["todos", "all", "a", ""]:
            to_download = all_eps
        elif ep_choice in ["ultimo", "último", "u"]:
            to_download = [all_eps[-1]]
        elif "-" in ep_choice:
            try:
                s, e = map(int, ep_choice.split("-"))
                to_download = [ep for ep in all_eps if s <= ep <= e]
            except ValueError:
                to_download = all_eps
        else:
            try:
                to_download = [int(ep_choice)]
            except ValueError:
                to_download = all_eps

        download_franchise_pipeline(service, [selected], current_dest, selected['title'], custom_episodes=to_download)


def show_main_menu():
    menu_table = Table(
        show_header=False,
        border_style="bright_blue",
        box=box.ROUNDED,
        padding=(0, 2),
        expand=True,
    )
    menu_table.add_column("Opción", style="bold bright_cyan", justify="center", width=6)
    menu_table.add_column("Descripción", style="white")

    menu_table.add_row("1", "🎭  Descargar por Género (Acción, Romance, Shounen, Fantasía, etc.)")
    menu_table.add_row("2", "🔍  Buscar y Descargar un Anime por Nombre")
    menu_table.add_row("3", "📁  Cambiar Carpeta de Destino (Lugar Especial)")
    menu_table.add_row("4", "📂  Abrir Carpeta de Descargas en el Explorador de Windows")
    menu_table.add_row("5", "🖥️   Abrir Interfaz Gráfica de Escritorio (Ventana Visual)")
    menu_table.add_row("6", "🌐  Abrir Interfaz Web en el Navegador")
    menu_table.add_row("0", "❌  Salir del Programa")

    console.print(Panel(menu_table, title="[bold yellow]📋 Menú Principal[/bold yellow]", border_style="bright_blue", box=box.ROUNDED))


def main():
    service = UnifiedAnimeService()
    current_dest = os.path.abspath("descargas")
    print_banner(current_dest)

    while True:
        show_main_menu()
        option = Prompt.ask(
            "[bold yellow]Selecciona una opción[/bold yellow]",
            choices=["1", "2", "3", "4", "5", "6", "0"],
            default="1"
        )

        if option == "1":
            handle_genre_mode(service, current_dest)
        elif option == "2":
            handle_search_mode(service, current_dest)
        elif option == "3":
            new_path = Prompt.ask("[bold cyan]Escribe la nueva ruta completa para guardar los animes[/bold cyan]").strip()
            if new_path:
                os.makedirs(new_path, exist_ok=True)
                current_dest = os.path.abspath(new_path)
                print_banner(current_dest)
                console.print(f"[bold green]✔ Carpeta actualizada a:[/bold green] [cyan]{current_dest}[/cyan]\n")
        elif option == "4":
            os.makedirs(current_dest, exist_ok=True)
            if sys.platform == "win32":
                os.startfile(current_dest)
            console.print("[bold green]✔ Abriendo carpeta en el Explorador de Windows...[/bold green]\n")
        elif option == "5":
            console.print("[bold cyan]🖥️  Abriendo Interfaz Gráfica de Escritorio...[/bold cyan]\n")
            subprocess.Popen([sys.executable, os.path.join(os.path.dirname(__file__), "gui.py")])
        elif option == "6":
            console.print("[bold cyan]🌐 Iniciando Interfaz Web en tu navegador...[/bold cyan]\n")
            subprocess.Popen([sys.executable, os.path.join(os.path.dirname(__file__), "web_gui.py")])
        elif option == "0":
            console.print("\n[bold yellow]👋 ¡Hasta luego! Que disfrutes tus animes.[/bold yellow]")
            break


if __name__ == "__main__":
    if "--cli" in sys.argv or "--consola" in sys.argv:
        try:
            main()
        except KeyboardInterrupt:
            console.print("\n[bold yellow]Operación cancelada por el usuario.[/bold yellow]")
            sys.exit(0)
    else:
        from gui import main as run_desktop_gui
        run_desktop_gui()
