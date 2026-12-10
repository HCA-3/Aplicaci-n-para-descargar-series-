"""
Módulo avanzado de descarga para Anime Downloader Pro.
Incluye:
- Reanudación automática (HTTP Range)
- Cálculo en tiempo real de Velocidad (MB/s) y Tiempo Restante (ETA)
- Verificación de integridad de archivos de video (.mp4) para evitar archivos corruptos o páginas HTML
- Respaldo automático con yt-dlp para servidores embebidos (Streamtape, Okru, VOE, YourUpload, Mp4upload, etc.)
- Descarga automática de portadas (cover.jpg)
"""

import os
import re
import time
import inspect
import requests
from rich.progress import (
    Progress,
    SpinnerColumn,
    BarColumn,
    TextColumn,
    DownloadColumn,
    TransferSpeedColumn,
    TimeRemainingColumn,
)
from rich.console import Console

console = Console()


def sanitize_filename(name):
    """Limpia un nombre de archivo para que sea válido en Windows."""
    cleaned = re.sub(r'[\\/*?:"<>|]', "", name or "")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned or "Anime"


def format_eta(seconds):
    """Formatea segundos restantes en un texto legible (ej. '02m 15s' o '35s')."""
    if seconds is None or seconds < 0 or seconds > 86400:
        return "--:--"
    secs = int(seconds)
    if secs < 60:
        return f"{secs}s"
    mins, rem_s = divmod(secs, 60)
    if mins < 60:
        return f"{mins:02d}m {rem_s:02d}s"
    hrs, rem_m = divmod(mins, 60)
    return f"{hrs}h {rem_m:02d}m"


def verify_mp4_integrity(filepath, min_size_bytes=512 * 1024):
    """
    Verifica que un archivo .mp4 descargado sea un video real e íntegro:
    - Mayor al tamaño mínimo (por defecto 512 KB)
    - No sea una página de error HTML disfrazada de .mp4
    - Contenga cabeceras válidas de contenedor multimedia (MP4 ftyp/moov/mdat, MKV/WebM o MPEG-TS)
    """
    try:
        if not filepath or not os.path.exists(filepath):
            return False
        size = os.path.getsize(filepath)
        if size < min_size_bytes:
            return False

        with open(filepath, "rb") as f:
            header = f.read(512)

        if not header or len(header) < 12:
            return False

        header_lower = header[:120].lstrip().lower()
        # Si el servidor devolvió una página HTML en vez de video
        if header_lower.startswith(b"<!doctype") or header_lower.startswith(b"<html") or b"<head>" in header_lower:
            return False

        # Firmas comunes de contenedores de video (MP4 ISO Base Media, Matroska/WebM, MPEG-TS, FLV)
        if (
            b"ftyp" in header[:64]
            or b"moov" in header[:64]
            or b"mdat" in header[:64]
            or b"wide" in header[:64]
            or header.startswith(b"\x1a\x45\xdf\xa3")
            or header.startswith(b"FLV")
            or header[0:1] == b"\x47"
        ):
            return True

        # Si no es texto plano ni HTML y supera varios MB, aceptarlo
        return size > 2 * 1024 * 1024
    except Exception:
        return False


def _notify_progress(progress, task_id, total, completed, speed_mbps=0.0, eta_str="--:--"):
    """Envía actualizaciones al objeto progress soportando tanto GUI extendida como Rich Progress."""
    if not progress or task_id is None:
        return
    try:
        sig = inspect.signature(progress.update)
        if "speed_mbps" in sig.parameters:
            progress.update(
                task_id,
                total=total,
                completed=completed,
                speed_mbps=speed_mbps,
                eta_str=eta_str,
            )
        else:
            progress.update(task_id, total=total, completed=completed)
    except Exception:
        try:
            progress.update(task_id, total=total, completed=completed)
        except Exception:
            pass


def download_with_ytdlp(url, destination_path, custom_headers=None, progress=None, task_id=None, should_stop=None):
    """
    Descarga un episodio utilizando yt-dlp como motor de extracción universal.
    Soporta cancelación inmediata mediante `should_stop` y reporte de velocidad/ETA.
    """
    try:
        import yt_dlp
    except ImportError:
        return False

    clean_url = url.replace("ytdlp://", "", 1).strip()
    temp_out = destination_path + ".ytdlp.mp4"

    def _hook(d):
        if should_stop and should_stop():
            raise yt_dlp.utils.DownloadCancelled("Cancelado por el usuario")

        if d.get("status") == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            completed = d.get("downloaded_bytes") or 0
            speed_bps = d.get("speed") or 0
            eta_secs = d.get("eta")
            speed_mbps = speed_bps / (1024 * 1024) if speed_bps else 0.0
            eta_str = format_eta(eta_secs)
            _notify_progress(progress, task_id, total, completed, speed_mbps=speed_mbps, eta_str=eta_str)

    ydl_opts = {
        "outtmpl": temp_out,
        "quiet": True,
        "no_warnings": True,
        "nocheckcertificate": True,
        "retries": 3,
        "fragment_retries": 3,
        "concurrent_fragment_downloads": 3,
        "progress_hooks": [_hook],
        "http_headers": {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
            ),
            **(custom_headers or {}),
        },
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([clean_url])

        if os.path.exists(temp_out) and verify_mp4_integrity(temp_out):
            if os.path.exists(destination_path):
                os.remove(destination_path)
            os.replace(temp_out, destination_path)
            return True
    except Exception:
        pass
    finally:
        # Si se canceló o falló y quedó un archivo corrupto vacío, limpiarlo
        if os.path.exists(temp_out) and not verify_mp4_integrity(temp_out):
            try:
                if os.path.getsize(temp_out) < 64 * 1024:
                    os.remove(temp_out)
            except Exception:
                pass

    return False


def download_file(url, destination_path, custom_headers=None, progress=None, task_id=None, should_stop=None):
    """
    Descarga un archivo .mp4 con soporte para reanudación, cálculo de velocidad (MB/s),
    tiempo estimado (ETA), verificación de integridad y respaldo con yt-dlp.
    """
    if not url:
        return False

    if should_stop and should_stop():
        return False

    if url.startswith("ytdlp://"):
        return download_with_ytdlp(
            url, destination_path, custom_headers=custom_headers,
            progress=progress, task_id=task_id, should_stop=should_stop
        )

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
        ),
    }
    if custom_headers:
        headers.update(custom_headers)

    part_file = destination_path + ".part"
    existing_bytes = 0
    if os.path.exists(part_file):
        existing_bytes = os.path.getsize(part_file)

    req_headers = dict(headers)
    if existing_bytes > 0:
        req_headers["Range"] = f"bytes={existing_bytes}-"

    try:
        response = requests.get(url, headers=req_headers, stream=True, timeout=20)

        # Rechazar respuestas HTML (enlaces caídos o páginas de espera)
        ctype = (response.headers.get("Content-Type") or "").lower()
        if "text/html" in ctype:
            response.close()
            if os.path.exists(part_file):
                try:
                    os.remove(part_file)
                except Exception:
                    pass
            return False

        if response.status_code == 206:
            mode = "ab"
            content_range = response.headers.get("Content-Range", "")
            if "/" in content_range:
                total_size = int(content_range.split("/")[-1])
            else:
                total_size = existing_bytes + int(response.headers.get("Content-Length", 0))
        elif response.status_code == 200:
            mode = "wb"
            existing_bytes = 0
            total_size = int(response.headers.get("Content-Length", 0))
        elif response.status_code == 416:
            response.close()
            if os.path.exists(part_file) and verify_mp4_integrity(part_file):
                os.replace(part_file, destination_path)
                return True
            return False
        else:
            response.close()
            return False

        _notify_progress(progress, task_id, total_size, existing_bytes, speed_mbps=0.0, eta_str="--:--")

        chunk_size = 1024 * 128  # 128 KB para mayor rendimiento
        start_time = time.time()
        session_downloaded = 0
        last_ui_update = 0.0

        with open(part_file, mode) as f:
            for chunk in response.iter_content(chunk_size=chunk_size):
                if should_stop and should_stop():
                    try:
                        response.close()
                    except Exception:
                        pass
                    return False
                if chunk:
                    f.write(chunk)
                    chunk_len = len(chunk)
                    existing_bytes += chunk_len
                    session_downloaded += chunk_len

                    now = time.time()
                    if now - last_ui_update >= 0.15 or existing_bytes >= total_size:
                        last_ui_update = now
                        elapsed = max(0.001, now - start_time)
                        speed_bps = session_downloaded / elapsed
                        speed_mbps = speed_bps / (1024 * 1024)
                        remaining_bytes = max(0, total_size - existing_bytes) if total_size > 0 else 0
                        eta_secs = (remaining_bytes / speed_bps) if (speed_bps > 0 and total_size > 0) else None
                        _notify_progress(
                            progress, task_id, total_size, existing_bytes,
                            speed_mbps=speed_mbps, eta_str=format_eta(eta_secs)
                        )

        if os.path.exists(part_file):
            if verify_mp4_integrity(part_file):
                if os.path.exists(destination_path):
                    os.remove(destination_path)
                os.replace(part_file, destination_path)
                return True
            else:
                try:
                    os.remove(part_file)
                except Exception:
                    pass
                return False

    except Exception:
        return False

    return False


def download_cover_image(image_url, target_dir, session=None):
    """
    Descarga la imagen de portada (cover.jpg) dentro de la carpeta del anime
    para enriquecer la biblioteca visual del escritorio.
    """
    if not image_url or not image_url.startswith("http") or not target_dir:
        return None
    os.makedirs(target_dir, exist_ok=True)
    cover_path = os.path.join(target_dir, "cover.jpg")
    if os.path.exists(cover_path) and os.path.getsize(cover_path) > 1024:
        return cover_path
    try:
        s = session or requests.Session()
        r = s.get(image_url, headers={"User-Agent": "Mozilla/5.0"}, timeout=8)
        if r.status_code == 200 and len(r.content) > 1024:
            with open(cover_path, "wb") as f:
                f.write(r.content)
            return cover_path
    except Exception:
        pass
    return None


def create_progress_bar():
    """Crea una barra de progreso visual de Rich configurada para descargas en consola."""
    return Progress(
        SpinnerColumn(),
        TextColumn("[bold cyan]{task.fields[filename]}"),
        BarColumn(bar_width=40),
        "[progress.percentage]{task.percentage:>3.1f}%",
        "•",
        DownloadColumn(),
        "•",
        TransferSpeedColumn(),
        "•",
        TimeRemainingColumn(),
        console=console,
    )
