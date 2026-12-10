"""Capa de proveedores externos (JKAnime, TioAnime, AnimeFLV) y servicio unificado."""

from .animeflv import AnimeFLVScraper
from .jkanime import JKAnimeScraper
from .service import UnifiedAnimeService, classify_anime_subfolder
from .tioanime import TioAnimeScraper

__all__ = [
    "AnimeFLVScraper",
    "JKAnimeScraper",
    "TioAnimeScraper",
    "UnifiedAnimeService",
    "classify_anime_subfolder",
]
