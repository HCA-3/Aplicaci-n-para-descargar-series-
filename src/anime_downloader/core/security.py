"""
Módulo de Seguridad Defensiva para Descargas (AppSec).
Implementa controles de ingeniería de seguridad para proteger al usuario frente a:
- SSRF y redirecciones maliciosas hacia redes privadas/localhost (CWE-918 / CWE-601)
- Archivos ejecutables, scripts o malware disfrazados de video o imagen (CWE-434)
- Path Traversal, symlinks, spoofing Unicode (RLO) y nombres reservados de Windows (CWE-22 / CWE-59)
- Agotamiento de disco / streams infinitos (CWE-400 / CWE-770)
- Interceptación MitM por desactivación de verificación TLS (CWE-295)
"""

import ipaddress
import os
import re
import shutil
import socket
import unicodedata
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests

# Límites de seguridad por defecto (ajustables de forma segura desde Configuración)
MAX_VIDEO_SIZE_BYTES = 4 * 1024 * 1024 * 1024  # 4 GB máx. por archivo de video
MIN_VIDEO_SIZE_BYTES = 512 * 1024              # 512 KB mín. para considerar video válido
MAX_COVER_SIZE_BYTES = 5 * 1024 * 1024         # 5 MB máx. para portadas cover.jpg
MIN_FREE_DISK_BYTES = 256 * 1024 * 1024        # 256 MB de espacio libre mínimo reservado en disco
MAX_REDIRECTS = 5
MAX_FILENAME_LENGTH = 140


def configure_security_limits(max_video_gb=None, min_free_disk_mb=None):
    """Ajusta los límites de seguridad en tiempo de ejecución dentro de rangos seguros."""
    global MAX_VIDEO_SIZE_BYTES, MIN_FREE_DISK_BYTES
    if max_video_gb is not None:
        gb = max(1.0, min(16.0, float(max_video_gb)))
        MAX_VIDEO_SIZE_BYTES = int(gb * 1024 * 1024 * 1024)
    if min_free_disk_mb is not None:
        mb = max(64, min(4096, int(min_free_disk_mb)))
        MIN_FREE_DISK_BYTES = int(mb * 1024 * 1024)

ALLOWED_SCHEMES = {"http", "https"}
ALLOWED_VIDEO_EXTENSIONS = {".mp4"}
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}

# Nombres de dispositivo reservados en Windows (CWE-22 / DoS en filesystem)
WINDOWS_RESERVED_NAMES = {
    "CON", "PRN", "AUX", "NUL",
    "COM1", "COM2", "COM3", "COM4", "COM5", "COM6", "COM7", "COM8", "COM9",
    "LPT1", "LPT2", "LPT3", "LPT4", "LPT5", "LPT6", "LPT7", "LPT8", "LPT9",
}

# Caracteres Unicode bidireccionales usados para spoofing de extensiones (ej. RLO U+202E)
DANGEROUS_UNICODE_CHARS = {
    "\u202a", "\u202b", "\u202c", "\u202d", "\u202e",
    "\u2066", "\u2067", "\u2068", "\u2069", "\u200e", "\u200f", "\ufeff",
}

# Content-Types explícitamente bloqueados para descargas de video
DANGEROUS_CONTENT_TYPES = (
    "text/html",
    "text/plain",
    "text/javascript",
    "application/javascript",
    "application/x-javascript",
    "application/json",
    "application/xml",
    "text/xml",
    "application/x-msdownload",
    "application/x-msdos-program",
    "application/x-dosexec",
    "application/x-executable",
    "application/x-msi",
    "application/x-sh",
    "application/x-bat",
    "application/x-csh",
    "application/zip",
    "application/x-rar-compressed",
    "application/x-7z-compressed",
    "application/java-archive",
    "application/pdf",
)

# Firmas binarias (magic bytes) de ejecutables, archivos comprimidos y scripts prohibidos
DANGEROUS_MAGIC_PREFIXES = (
    b"MZ",                       # Windows PE (.exe, .dll, .scr, .com)
    b"\x7fELF",                  # Linux ELF executable
    b"\xca\xfe\xba\xbe",         # Mach-O / Java class
    b"\xfe\xed\xfa\xce",         # Mach-O 32-bit
    b"\xfe\xed\xfa\xcf",         # Mach-O 64-bit
    b"\xcf\xfa\xed\xfe",         # Mach-O 64-bit LE
    b"PK\x03\x04",               # ZIP / JAR / APK / Office Macro
    b"PK\x05\x06",               # Empty ZIP
    b"Rar!\x1a\x07",             # RAR archive
    b"7z\xbc\xaf\x27\x1c",       # 7-Zip archive
    b"\xd0\xcf\x11\xe0\xa1\xb1", # Windows MSI / OLE2 compound doc
    b"%PDF-",                    # PDF
    b"#!",                       # Shell / Python / Perl script
    b"<?php",                    # PHP script
    b"<!doctype",                # HTML
    b"<html",                    # HTML
    b"<script",                  # Inline JS/HTML
    b"<?xml",                    # XML / SVG
    b"<svg",                     # SVG (vector XSS)
    b"MSCF",                     # Microsoft CAB installer
    b"L\x00\x00\x00",            # Windows .lnk shortcut
)


class SecurityError(Exception):
    """Excepción lanzada cuando una descarga o ruta incumple una política de seguridad."""


def sanitize_filename_strict(name, fallback="Anime", max_length=MAX_FILENAME_LENGTH):
    """
    Sanitiza nombres de archivo/carpeta contra:
    - Caracteres inválidos en Windows/POSIX y secuencias de traversal ('..')
    - Caracteres de control ASCII (0x00-0x1F) y bidi spoofing Unicode (U+202E, etc.)
    - Nombres reservados de dispositivos Windows (CON, NUL, PRN, COM1...)
    - Puntos o espacios finales (que Windows recorta silenciosamente)
    """
    if not name:
        return fallback

    # Normalizar Unicode y eliminar caracteres bidi/control
    cleaned = unicodedata.normalize("NFKC", str(name))
    cleaned = "".join(
        ch for ch in cleaned
        if ch not in DANGEROUS_UNICODE_CHARS and ord(ch) >= 32 and ord(ch) != 127
    )

    # Eliminar separadores de ruta, caracteres prohibidos y secuencias de traversal
    cleaned = cleaned.replace("..", " ")
    cleaned = re.sub(r'[\\/*?:"<>|]', "", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .")

    if not cleaned:
        return fallback

    # Proteger contra nombres reservados de Windows (incluyendo con extensión)
    stem = cleaned.split(".")[0].upper()
    if stem in WINDOWS_RESERVED_NAMES:
        cleaned = f"_{cleaned}"

    if len(cleaned) > max_length:
        cleaned = cleaned[:max_length].rstrip(" .")

    return cleaned or fallback


def ensure_safe_path(base_dir, target_path, allowed_extensions=None):
    """
    Garantiza que `target_path` resuelve estrictamente dentro de `base_dir`
    (sin Path Traversal ni symlinks) y, si se indica, con una extensión permitida.
    """
    if not base_dir or not target_path:
        raise SecurityError("Ruta base o destino vacía.")

    base_real = os.path.realpath(os.path.abspath(str(base_dir)))
    target_abs = os.path.abspath(str(target_path))

    # Bloquear symlinks en el archivo destino o en su directorio padre inmediato
    p_target = Path(target_abs)
    if p_target.is_symlink():
        raise SecurityError(f"Se bloqueó escritura sobre enlace simbólico: {target_path}")

    target_real = os.path.realpath(target_abs)
    try:
        common = os.path.commonpath([base_real, target_real])
    except ValueError as exc:
        raise SecurityError("La ruta destino apunta a otra unidad o volumen fuera de la carpeta base.") from exc

    if os.path.normcase(common) != os.path.normcase(base_real):
        raise SecurityError(f"Intento de Path Traversal bloqueado: {target_path}")

    if allowed_extensions is not None:
        ext = os.path.splitext(target_real)[1].lower()
        if ext not in allowed_extensions:
            raise SecurityError(f"Extensión no permitida '{ext}' para {os.path.basename(target_real)}")

    return target_real


def validate_safe_directory(folder_path):
    """Valida que una carpeta elegida por el usuario sea segura y no apunte a rutas críticas del sistema."""
    if not folder_path or not str(folder_path).strip():
        raise SecurityError("La ruta de carpeta está vacía.")

    raw = str(folder_path).strip()
    if "\x00" in raw:
        raise SecurityError("Carácter nulo detectado en la ruta.")

    resolved = os.path.realpath(os.path.abspath(raw))
    resolved_low = resolved.lower().rstrip("\\/")

    # Evitar directorios críticos de Windows o raíz pura del sistema
    forbidden_roots = {
        "c:",
        "c:\\windows",
        "c:\\windows\\system32",
        "c:\\program files",
        "c:\\program files (x86)",
        "/",
        "/etc",
        "/usr",
        "/bin",
        "/sbin",
    }
    if resolved_low in forbidden_roots or resolved_low.startswith("c:\\windows\\"):
        raise SecurityError(f"No se permite usar una carpeta crítica del sistema: {resolved}")

    return resolved


def _is_forbidden_ip(ip_str):
    """Retorna True si la IP es privada, loopback, link-local, reservada o multicast (anti-SSRF)."""
    try:
        ip_obj = ipaddress.ip_address(ip_str)
    except ValueError:
        return True

    return (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    )


def validate_download_url(url, resolve_dns=True):
    """
    Valida una URL de descarga contra SSRF, esquemas peligrosos y hosts internos:
    - Solo permite http:// y https://
    - Bloquea credenciales embebidas (user:pass@host)
    - Bloquea localhost, dominios .local/.internal y direcciones IP privadas/loopback/metadata
    """
    if not url or not isinstance(url, str):
        raise SecurityError("URL de descarga vacía o inválida.")

    clean_url = url.strip()
    if any(ord(c) < 32 for c in clean_url):
        raise SecurityError("URL contiene caracteres de control inválidos.")

    parsed = urlparse(clean_url)
    if parsed.scheme.lower() not in ALLOWED_SCHEMES:
        raise SecurityError(f"Esquema de URL no permitido: '{parsed.scheme}'")

    if not parsed.hostname:
        raise SecurityError("URL sin nombre de host válido.")

    if parsed.username or parsed.password:
        raise SecurityError("Se bloqueó URL con credenciales embebidas.")

    host = parsed.hostname.lower().strip(".")
    if host in {"localhost", "localhost.localdomain", "ip6-localhost", "ip6-loopback"} or host.endswith(
        (".local", ".internal", ".localhost")
    ):
        raise SecurityError(f"Host local/interno bloqueado por política anti-SSRF: '{host}'")

    # Si el host es directamente una IP literal, validarla de inmediato
    ip_literal = None
    try:
        ip_literal = ipaddress.ip_address(host)
    except ValueError:
        ip_literal = None

    if ip_literal is not None:
        if _is_forbidden_ip(str(ip_literal)):
            raise SecurityError(f"IP privada o reservada bloqueada por anti-SSRF: '{host}'")
        return clean_url

    # Resolver DNS y verificar que TODAS las IPs resueltas sean públicas
    if resolve_dns:
        try:
            port = parsed.port or (443 if parsed.scheme.lower() == "https" else 80)
            addr_infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
            if not addr_infos:
                raise SecurityError(f"No se pudo resolver el host: '{host}'")
            for _, _, _, _, sockaddr in addr_infos:
                ip_addr = sockaddr[0]
                if _is_forbidden_ip(ip_addr):
                    raise SecurityError(
                        f"El dominio '{host}' resolvió a una IP privada/interna ({ip_addr}); bloqueado por anti-SSRF."
                    )
        except SecurityError:
            raise
        except socket.gaierror as exc:
            raise SecurityError(f"Error resolviendo DNS para '{host}': {exc}") from exc

    return clean_url


def check_disk_space(target_path, expected_bytes=0, min_free_bytes=None):
    """Comprueba que haya espacio suficiente en disco antes de iniciar la escritura."""
    if min_free_bytes is None:
        min_free_bytes = MIN_FREE_DISK_BYTES
    check_dir = target_path if os.path.isdir(target_path) else os.path.dirname(os.path.abspath(target_path))
    os.makedirs(check_dir, exist_ok=True)
    usage = shutil.disk_usage(check_dir)
    required = max(0, int(expected_bytes or 0)) + min_free_bytes
    if usage.free < required:
        free_mb = usage.free / (1024 * 1024)
        req_mb = required / (1024 * 1024)
        raise SecurityError(
            f"Espacio en disco insuficiente ({free_mb:.1f} MB libres; se requieren al menos {req_mb:.1f} MB)."
        )


def is_dangerous_content_type(content_type):
    """Verifica si el encabezado HTTP Content-Type corresponde a un tipo peligroso o no multimedia."""
    if not content_type:
        return False
    ctype = content_type.split(";")[0].strip().lower()
    return any(ctype == bad or ctype.startswith(bad) for bad in DANGEROUS_CONTENT_TYPES)


def has_dangerous_magic_bytes(header_bytes):
    """Detecta cabeceras de ejecutables, scripts, archivos comprimidos o HTML maliciosos."""
    if not header_bytes:
        return True
    stripped_low = header_bytes[:128].lstrip().lower()
    for sig in DANGEROUS_MAGIC_PREFIXES:
        if sig.isalpha() or sig.startswith((b"<", b"#", b"%", b"7z", b"pk", b"rar")):
            if stripped_low.startswith(sig.lower()):
                return True
        if header_bytes.startswith(sig):
            return True
    if b"<head>" in stripped_low or b"<script" in stripped_low:
        return True
    return False


def is_valid_video_magic(header_bytes):
    """
    Validación estricta por magic bytes de contenedores de video reales:
    - ISO Base Media / MP4 / M4V / MOV ('ftyp', 'moov', 'mdat', 'free', 'wide' en offset 4..64)
    - Matroska / WebM (EBML: 1A 45 DF A3)
    - FLV ('FLV\\x01')
    - MPEG-TS (paquetes de 188 bytes con byte de sincronización 0x47 repetido)
    """
    if not header_bytes or len(header_bytes) < 12:
        return False

    if has_dangerous_magic_bytes(header_bytes):
        return False

    # 1. MP4 / ISO BMFF: box type en bytes 4..8 o dentro de los primeros 64 bytes
    box_type = header_bytes[4:8]
    if box_type in {b"ftyp", b"moov", b"mdat", b"free", b"skip", b"wide", b"pnot"}:
        return True
    if any(atom in header_bytes[:64] for atom in (b"ftyp", b"moov", b"mdat")):
        return True

    # 2. Matroska / WebM
    if header_bytes.startswith(b"\x1a\x45\xdf\xa3"):
        return True

    # 3. Flash Video (FLV)
    if header_bytes.startswith(b"FLV\x01"):
        return True

    # 4. MPEG-TS (verificar sincronización en offset 0 y 188 para evitar falsos positivos con 'G')
    if len(header_bytes) >= 377 and header_bytes[0] == 0x47 and header_bytes[188] == 0x47 and header_bytes[376] == 0x47:
        return True

    return False


def is_valid_image_magic(data):
    """Valida que los bytes descargados correspondan realmente a una imagen JPEG, PNG o WebP."""
    if not data or len(data) < 16:
        return False
    if has_dangerous_magic_bytes(data[:128]):
        return False
    # JPEG
    if data.startswith(b"\xff\xd8\xff"):
        return True
    # PNG
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return True
    # WebP
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return True
    return False


def safe_http_get(url, headers=None, stream=True, timeout=20, session=None, max_redirects=MAX_REDIRECTS):
    """
    Ejecuta una petición HTTP GET segura con:
    - Validación TLS estricta (`verify=True`)
    - Validación anti-SSRF en la URL inicial y en CADA redirección HTTP (301/302/303/307/308)
    - Límite estricto de saltos de redirección
    """
    current_url = validate_download_url(url, resolve_dns=True)
    req_headers = dict(headers or {})
    client = session or requests

    for _ in range(max_redirects + 1):
        response = client.get(
            current_url,
            headers=req_headers,
            stream=stream,
            timeout=timeout,
            allow_redirects=False,
            verify=True,
        )

        if response.status_code in (301, 302, 303, 307, 308):
            location = response.headers.get("Location")
            response.close()
            if not location:
                raise SecurityError("Redirección HTTP sin encabezado Location.")
            next_url = urljoin(current_url, location.strip())
            # No reenviar cabeceras sensibles (Authorization/Cookie) si cambia el dominio
            if urlparse(next_url).netloc.lower() != urlparse(current_url).netloc.lower():
                req_headers.pop("Authorization", None)
                req_headers.pop("Cookie", None)
            current_url = validate_download_url(next_url, resolve_dns=True)
            continue

        return response

    raise SecurityError(f"Se superó el límite máximo de {max_redirects} redirecciones.")
