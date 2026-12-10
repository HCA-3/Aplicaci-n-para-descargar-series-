"""
Módulo avanzado y endurecido de descarga para Anime Downloader Pro.
Controles de seguridad integrados:
- Validación anti-SSRF en URL inicial y en cada redirección HTTP (safe_http_get)
- Verificación estricta TLS (verify=True y nocheckcertificate=False)
- Inspección de Content-Type y Magic Bytes en el primer chunk y al finalizar (bloquea ejecutables/HTML/ZIP)
- Confinamiento de rutas (anti Path Traversal y bloqueo de symlinks)
- Límite de tamaño máximo (4 GB video / 5 MB portada) y verificación de espacio libre en disco
- Respaldo seguro con yt-dlp (ignoreconfig, noplaylist, sin template injection)
"""

import inspect
import os
import time
import uuid
from pathlib import Path

from rich.console import Console
from rich.progress import (
    BarColumn,
    DownloadColumn,
    Progress,
    SpinnerColumn,
    TextColumn,
    TimeRemainingColumn,
    TransferSpeedColumn,
)

from anime_downloader.core import security as _sec
from anime_downloader.core.security import (
    ALLOWED_VIDEO_EXTENSIONS,
    MAX_COVER_SIZE_BYTES,
    MIN_VIDEO_SIZE_BYTES,
    SecurityError,
    check_disk_space,
    ensure_safe_path,
    has_dangerous_magic_bytes,
    is_dangerous_content_type,
    is_valid_image_magic,
    is_valid_video_magic,
    safe_http_get,
    sanitize_filename_strict,
    validate_download_url,
)

console = Console()


def sanitize_filename(name):
    """Limpia y endurece un nombre de archivo para que sea seguro en Windows y POSIX."""
    return sanitize_filename_strict(name, fallback="Anime")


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


def verify_mp4_integrity(filepath, min_size_bytes=MIN_VIDEO_SIZE_BYTES):
    """
    Verifica estrictamente que un archivo descargado sea un video real e íntegro:
    - No es un enlace simbólico (symlink)
    - Tamaño dentro del rango seguro (min_size_bytes .. MAX_VIDEO_SIZE_BYTES)
    - No contiene firmas de ejecutables, scripts, HTML, PDF ni archivos comprimidos
    - Posee magic bytes auténticos de contenedor multimedia (MP4/ISO BMFF, MKV/WebM, FLV o MPEG-TS)
    """
    try:
        if not filepath or not os.path.exists(filepath):
            return False
        if Path(filepath).is_symlink():
            return False

        size = os.path.getsize(filepath)
        if size < min_size_bytes or size > _sec.MAX_VIDEO_SIZE_BYTES:
            return False

        with open(filepath, "rb") as f:
            header = f.read(512)

        return is_valid_video_magic(header)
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


def _safe_remove(path):
    """Elimina un archivo temporal sin lanzar excepciones."""
    if path and os.path.exists(path):
        try:
            os.remove(path)
        except Exception:
            pass


def _report_security(security_callback, message):
    if security_callback:
        try:
            security_callback(f"🛡️ [Seguridad] {message}")
        except Exception:
            pass


def download_with_ytdlp(
    url,
    destination_path,
    custom_headers=None,
    progress=None,
    task_id=None,
    should_stop=None,
    base_dir=None,
    security_callback=None,
):
    """
    Descarga un episodio utilizando yt-dlp endurecido:
    - Valida URL anti-SSRF antes de invocar yt-dlp
    - TLS verificado estrictamente (nocheckcertificate=False)
    - ignoreconfig=True, noplaylist=True, max_filesize=MAX_VIDEO_SIZE_BYTES
    - Nombre temporal aleatorio seguro (inmune a template injection con '%')
    - Validación estricta de magic bytes antes del reemplazo atómico
    """
    try:
        import yt_dlp
    except ImportError:
        return False

    clean_url = url.replace("ytdlp://", "", 1).strip()

    try:
        clean_url = validate_download_url(clean_url, resolve_dns=True)
        dest_dir = os.path.dirname(os.path.abspath(destination_path))
        safe_dest = ensure_safe_path(base_dir or dest_dir, destination_path, allowed_extensions=ALLOWED_VIDEO_EXTENSIONS)
        check_disk_space(dest_dir, expected_bytes=50 * 1024 * 1024)
    except SecurityError as exc:
        _report_security(security_callback, f"Bloqueado antes de yt-dlp: {exc}")
        return False

    # Archivo temporal con nombre seguro sin '%' para evitar template injection en yt-dlp
    temp_name = f".tmp_{uuid.uuid4().hex}.mp4"
    temp_out = os.path.join(os.path.dirname(safe_dest), temp_name)

    def _hook(d):
        if should_stop and should_stop():
            raise yt_dlp.utils.DownloadCancelled("Cancelado por el usuario")

        if d.get("status") == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            completed = d.get("downloaded_bytes") or 0
            if completed > _sec.MAX_VIDEO_SIZE_BYTES or total > _sec.MAX_VIDEO_SIZE_BYTES:
                raise yt_dlp.utils.DownloadCancelled("Tamaño máximo de seguridad excedido")
            speed_bps = d.get("speed") or 0
            eta_secs = d.get("eta")
            speed_mbps = speed_bps / (1024 * 1024) if speed_bps else 0.0
            eta_str = format_eta(eta_secs)
            _notify_progress(progress, task_id, total, completed, speed_mbps=speed_mbps, eta_str=eta_str)

    safe_headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
        )
    }
    if custom_headers:
        for k, v in custom_headers.items():
            if str(k).lower() in {"referer", "origin", "accept-language"}:
                safe_headers[k] = v

    ydl_opts = {
        "outtmpl": temp_out,
        "quiet": True,
        "no_warnings": True,
        "ignoreconfig": True,
        "noplaylist": True,
        "nocheckcertificate": False,
        "restrictfilenames": True,
        "allow_unplayable_formats": False,
        "max_filesize": _sec.MAX_VIDEO_SIZE_BYTES,
        "retries": 2,
        "fragment_retries": 2,
        "concurrent_fragment_downloads": 3,
        "progress_hooks": [_hook],
        "http_headers": safe_headers,
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([clean_url])

        if os.path.exists(temp_out):
            if verify_mp4_integrity(temp_out):
                if os.path.exists(safe_dest):
                    os.remove(safe_dest)
                os.replace(temp_out, safe_dest)
                return True
            else:
                _report_security(security_callback, "Archivo descargado por yt-dlp rechazado: firma de video inválida.")
                _safe_remove(temp_out)
                return False
    except Exception:
        pass
    finally:
        if os.path.exists(temp_out):
            _safe_remove(temp_out)

    return False


def download_file(
    url,
    destination_path,
    custom_headers=None,
    progress=None,
    task_id=None,
    should_stop=None,
    base_dir=None,
    security_callback=None,
):
    """
    Descarga segura de un archivo .mp4 con:
    - Anti-SSRF + verificación TLS estricta en URL y redirecciones
    - Validación anti-Path Traversal y bloqueo de symlinks
    - Inspección de Content-Type y magic bytes en el primer chunk y al cerrar
    - Límite de tamaño máximo (4 GB) y verificación de espacio libre en disco
    - Reanudación HTTP Range segura y reemplazo atómico
    """
    if not url:
        return False

    if should_stop and should_stop():
        return False

    if url.startswith("ytdlp://"):
        return download_with_ytdlp(
            url,
            destination_path,
            custom_headers=custom_headers,
            progress=progress,
            task_id=task_id,
            should_stop=should_stop,
            base_dir=base_dir,
            security_callback=security_callback,
        )

    try:
        dest_dir = os.path.dirname(os.path.abspath(destination_path))
        os.makedirs(dest_dir, exist_ok=True)
        safe_dest = ensure_safe_path(base_dir or dest_dir, destination_path, allowed_extensions=ALLOWED_VIDEO_EXTENSIONS)
        part_file = safe_dest + ".part"
        if Path(part_file).is_symlink():
            raise SecurityError("Se detectó un enlace simbólico en el archivo temporal .part.")
        check_disk_space(dest_dir, expected_bytes=0)
    except SecurityError as exc:
        _report_security(security_callback, str(exc))
        return False

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
        ),
    }
    if custom_headers:
        for k, v in custom_headers.items():
            if str(k).lower() in {"referer", "origin", "accept-language", "user-agent"}:
                headers[k] = v

    existing_bytes = 0
    if os.path.exists(part_file):
        # Si el .part previo tiene magic bytes peligrosos, descartarlo antes de reanudar
        try:
            with open(part_file, "rb") as pf:
                prev_head = pf.read(512)
            if prev_head and has_dangerous_magic_bytes(prev_head):
                _safe_remove(part_file)
            else:
                existing_bytes = os.path.getsize(part_file)
                if existing_bytes > _sec.MAX_VIDEO_SIZE_BYTES:
                    _safe_remove(part_file)
                    existing_bytes = 0
        except Exception:
            _safe_remove(part_file)
            existing_bytes = 0

    req_headers = dict(headers)
    if existing_bytes > 0:
        req_headers["Range"] = f"bytes={existing_bytes}-"

    response = None
    try:
        response = safe_http_get(url, headers=req_headers, stream=True, timeout=20)

        # 1. Bloquear Content-Types peligrosos (HTML, ejecutables, scripts, comprimidos, PDF)
        ctype = response.headers.get("Content-Type", "")
        if is_dangerous_content_type(ctype):
            _report_security(security_callback, f"Descarga bloqueada por Content-Type sospechoso: '{ctype}'")
            _safe_remove(part_file)
            return False

        # 2. Interpretar estado HTTP y tamaño esperado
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
            if os.path.exists(part_file) and verify_mp4_integrity(part_file):
                os.replace(part_file, safe_dest)
                return True
            _safe_remove(part_file)
            return False
        else:
            return False

        # 3. Validar cuota de tamaño y espacio en disco disponible
        if total_size > _sec.MAX_VIDEO_SIZE_BYTES:
            _report_security(
                security_callback,
                f"Archivo rechazado: excede el límite máximo seguro ({total_size / (1024**3):.2f} GB).",
            )
            return False

        remaining_needed = max(0, total_size - existing_bytes) if total_size > 0 else 0
        check_disk_space(dest_dir, expected_bytes=remaining_needed)

        _notify_progress(progress, task_id, total_size, existing_bytes, speed_mbps=0.0, eta_str="--:--")

        chunk_size = 1024 * 128  # 128 KB
        start_time = time.time()
        session_downloaded = 0
        last_ui_update = 0.0
        checked_first_chunk = (mode == "ab" and existing_bytes >= 512)

        with open(part_file, mode) as f:
            for chunk in response.iter_content(chunk_size=chunk_size):
                if should_stop and should_stop():
                    return False
                if not chunk:
                    continue

                # 4. Inspección inmediata de magic bytes en el primer bloque descargado
                if not checked_first_chunk:
                    checked_first_chunk = True
                    if has_dangerous_magic_bytes(chunk[:512]):
                        _report_security(
                            security_callback,
                            "¡Descarga abortada al instante! Firma binaria peligrosa o archivo no multimedia detectado.",
                        )
                        f.close()
                        _safe_remove(part_file)
                        return False

                chunk_len = len(chunk)
                if existing_bytes + chunk_len > _sec.MAX_VIDEO_SIZE_BYTES:
                    _report_security(security_callback, "Descarga abortada: el flujo superó el límite máximo configurado.")
                    f.close()
                    _safe_remove(part_file)
                    return False

                f.write(chunk)
                existing_bytes += chunk_len
                session_downloaded += chunk_len

                now = time.time()
                if now - last_ui_update >= 0.15 or (total_size > 0 and existing_bytes >= total_size):
                    last_ui_update = now
                    elapsed = max(0.001, now - start_time)
                    speed_bps = session_downloaded / elapsed
                    speed_mbps = speed_bps / (1024 * 1024)
                    remaining_bytes = max(0, total_size - existing_bytes) if total_size > 0 else 0
                    eta_secs = (remaining_bytes / speed_bps) if (speed_bps > 0 and total_size > 0) else None
                    _notify_progress(
                        progress,
                        task_id,
                        total_size,
                        existing_bytes,
                        speed_mbps=speed_mbps,
                        eta_str=format_eta(eta_secs),
                    )

        # 5. Verificar completitud frente a Content-Length y validar magic bytes finales del video
        if total_size > 0 and existing_bytes < total_size:
            return False

        if os.path.exists(part_file):
            if verify_mp4_integrity(part_file):
                if os.path.exists(safe_dest):
                    os.remove(safe_dest)
                os.replace(part_file, safe_dest)
                return True
            else:
                _report_security(
                    security_callback,
                    f"Archivo '{os.path.basename(safe_dest)}' eliminado: no pasó la verificación estricta de video MP4.",
                )
                _safe_remove(part_file)
                return False

    except SecurityError as exc:
        _report_security(security_callback, str(exc))
        return False
    except Exception:
        return False
    finally:
        if response is not None:
            try:
                response.close()
            except Exception:
                pass

    return False


def download_cover_image(image_url, target_dir, session=None, base_dir=None):
    """
    Descarga de forma segura la imagen de portada (cover.jpg):
    - Anti-SSRF + verificación TLS
    - Límite máximo de 5 MB (streaming controlado)
    - Verificación de magic bytes reales de imagen (JPEG/PNG/WebP)
    - Escritura atómica sin symlinks
    """
    if not image_url or not target_dir:
        return None

    try:
        os.makedirs(target_dir, exist_ok=True)
        cover_path = ensure_safe_path(
            base_dir or target_dir,
            os.path.join(target_dir, "cover.jpg"),
            allowed_extensions={".jpg"},
        )
    except SecurityError:
        return None

    if os.path.exists(cover_path) and os.path.getsize(cover_path) > 1024:
        return cover_path

    response = None
    temp_cover = cover_path + ".tmp"
    try:
        response = safe_http_get(
            image_url,
            headers={"User-Agent": "Mozilla/5.0"},
            stream=True,
            timeout=8,
            session=session,
        )
        if response.status_code != 200:
            return None

        clen = int(response.headers.get("Content-Length") or 0)
        if clen > MAX_COVER_SIZE_BYTES:
            return None

        chunks = []
        total = 0
        for chunk in response.iter_content(chunk_size=32768):
            if not chunk:
                continue
            total += len(chunk)
            if total > MAX_COVER_SIZE_BYTES:
                return None
            chunks.append(chunk)

        data = b"".join(chunks)
        if len(data) < 1024 or not is_valid_image_magic(data):
            return None

        with open(temp_cover, "wb") as f:
            f.write(data)
        os.replace(temp_cover, cover_path)
        return cover_path
    except Exception:
        _safe_remove(temp_cover)
        return None
    finally:
        if response is not None:
            try:
                response.close()
            except Exception:
                pass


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
