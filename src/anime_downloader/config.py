"""
Configuración centralizada del proyecto Anime Downloader Pro.
Define rutas base, encabezados HTTP estándar y el catálogo unificado de géneros.
"""

from pathlib import Path

# Raíz del repositorio (anime/)
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DOWNLOADS_DIR = PROJECT_ROOT / "descargas"
MEMORY_FILE = PROJECT_ROOT / "agent_memory.json"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
}

# Catálogo completo de géneros disponibles
ANIME_GENRES = {
    "Acción": "accion",
    "Artes Marciales": "artes-marciales",
    "Aventuras": "aventura",
    "Carreras": "carreras",
    "Ciencia Ficción": "ciencia-ficcion",
    "Comedia": "comedia",
    "Demencia": "demencia",
    "Demonios": "demonios",
    "Deportes": "deportes",
    "Drama": "drama",
    "Ecchi": "ecchi",
    "Escolares": "escolares",
    "Espacial": "espacial",
    "Fantasía": "fantasia",
    "Harem": "harem",
    "Histórico": "historico",
    "Infantil": "infantil",
    "Isekai": "isekai",
    "Josei": "josei",
    "Juegos": "juegos",
    "Magia / Isekai": "magia",
    "Mecha": "mecha",
    "Militar": "militar",
    "Misterio": "misterio",
    "Música": "musica",
    "Parodia": "parodia",
    "Policía": "policia",
    "Psicológico": "psicologico",
    "Recuentos de la vida": "recuentos-de-la-vida",
    "Romance": "romance",
    "Samurai": "samurai",
    "Seinen": "seinen",
    "Shoujo": "shoujo",
    "Shounen": "shounen",
    "Sobrenatural": "sobrenatural",
    "Superpoderes": "superpoderes",
    "Suspenso": "suspenso",
    "Terror": "terror",
    "Vampiros": "vampiros",
    "Yaoi": "yaoi",
    "Yuri": "yuri",
}
