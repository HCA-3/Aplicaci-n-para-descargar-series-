"""Capa de proveedores externos (JKAnime, TioAnime, AnimeFLV, Internet Archive) y servicio unificado."""

from .animeflv import AnimeFLVScraper
from .internet_archive import InternetArchiveProvider
from .jkanime import JKAnimeScraper
from .service import UnifiedAnimeService, classify_anime_subfolder
from .tioanime import TioAnimeScraper

__all__ = [
    "AnimeFLVScraper",
    "InternetArchiveProvider",
    "JKAnimeScraper",
    "TioAnimeScraper",
    "UnifiedAnimeService",
    "classify_anime_subfolder",
]
