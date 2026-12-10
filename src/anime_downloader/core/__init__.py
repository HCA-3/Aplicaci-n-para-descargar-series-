"""Capa de dominio y lógica de negocio (descarga, seguridad defensiva y agente IA)."""

from .agent import AnimeOrganizerAgent, NaiveBayesAnimeClassifier
from .downloader import (
    create_progress_bar,
    download_cover_image,
    download_file,
    download_with_ytdlp,
    format_eta,
    sanitize_filename,
    verify_mp4_integrity,
)
from .security import (
    MAX_COVER_SIZE_BYTES,
    MAX_VIDEO_SIZE_BYTES,
    SecurityError,
    check_disk_space,
    configure_security_limits,
    ensure_safe_path,
    has_dangerous_magic_bytes,
    is_dangerous_content_type,
    is_valid_image_magic,
    is_valid_video_magic,
    safe_http_get,
    sanitize_filename_strict,
    validate_download_url,
    validate_safe_directory,
)

__all__ = [
    "AnimeOrganizerAgent",
    "MAX_COVER_SIZE_BYTES",
    "MAX_VIDEO_SIZE_BYTES",
    "NaiveBayesAnimeClassifier",
    "SecurityError",
    "check_disk_space",
    "configure_security_limits",
    "create_progress_bar",
    "download_cover_image",
    "download_file",
    "download_with_ytdlp",
    "ensure_safe_path",
    "format_eta",
    "has_dangerous_magic_bytes",
    "is_dangerous_content_type",
    "is_valid_image_magic",
    "is_valid_video_magic",
    "safe_http_get",
    "sanitize_filename",
    "sanitize_filename_strict",
    "validate_download_url",
    "validate_safe_directory",
    "verify_mp4_integrity",
]
