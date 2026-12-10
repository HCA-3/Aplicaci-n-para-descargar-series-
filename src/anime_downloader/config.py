"""
Configuración centralizada del proyecto Anime & Series Downloader Pro.
Define rutas base, encabezados HTTP estándar, catálogo de géneros de anime
y catálogo multi-categoría de series, cine, caricaturas, documentales y cursos.
"""

from pathlib import Path

# Raíz del repositorio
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

# Catálogo completo de géneros de Anime (JKAnime / TioAnime / AnimeFLV)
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

# Catálogo Multi-Categoría (Anime + Series de TV + Cine + Caricaturas + Documentales + Educación)
# Las categorías abiertas usan la API oficial de Internet Archive (archive.org) con MP4 legales y directos.
MEDIA_CATEGORIES = {
    "🎌 Anime (Sub Español)": {
        "id": "anime",
        "provider": "anime",
        "folder_name": "",  # Mantiene retrocompatibilidad directa en [Destino]/[Género]/[Anime]
        "quick_genres": ["Acción", "Romance", "Shounen", "Fantasía", "Magia / Isekai"],
        "subgenres": ANIME_GENRES,
    },
    "📺 Series de TV Clásicas": {
        "id": "tv_series",
        "provider": "archive",
        "folder_name": "Series de TV",
        "base_query": "collection:(classic_tv OR television)",
        "quick_genres": ["Populares", "Ciencia Ficción", "Comedia", "Misterio", "En Español"],
        "subgenres": {
            "Populares": "collection:(classic_tv)",
            "Ciencia Ficción": 'collection:(classic_tv OR television) AND (subject:"sci-fi" OR subject:"science fiction" OR "space")',
            "Comedia": 'collection:(classic_tv OR television) AND (subject:"comedy" OR "sitcom")',
            "Misterio": 'collection:(classic_tv OR television) AND (subject:"mystery" OR subject:"detective" OR subject:"crime")',
            "Western": 'collection:(classic_tv OR television) AND (subject:"western")',
            "Drama": 'collection:(classic_tv OR television) AND (subject:"drama")',
            "Aventuras": 'collection:(classic_tv OR television) AND (subject:"adventure" OR subject:"action")',
            "En Español": 'collection:(classic_tv OR television OR movies) AND (language:(Spanish OR spa) OR "capitulo" OR "episodio")',
        },
    },
    "🎬 Cine y Películas": {
        "id": "movies",
        "provider": "archive",
        "folder_name": "Cine y Películas",
        "base_query": "collection:(feature_films OR sci_fi_horror OR comedy_films OR film_noir)",
        "quick_genres": ["Populares", "Ciencia Ficción", "Terror", "Comedia", "Cine en Español"],
        "subgenres": {
            "Populares": "collection:(feature_films)",
            "Ciencia Ficción": 'collection:(sci_fi_horror OR feature_films) AND (subject:"sci-fi" OR subject:"science fiction")',
            "Terror": 'collection:(sci_fi_horror OR feature_films) AND (subject:"horror")',
            "Comedia": 'collection:(comedy_films OR feature_films) AND (subject:"comedy")',
            "Cine Noir / Misterio": "collection:(film_noir)",
            "Acción / Aventuras": 'collection:(feature_films) AND (subject:"adventure" OR subject:"action")',
            "Drama Clásico": 'collection:(feature_films) AND (subject:"drama")',
            "Cine en Español": 'collection:(feature_films OR movies) AND (language:(Spanish OR spa) OR "pelicula completa")',
        },
    },
    "🎞️ Dibujos Animados": {
        "id": "cartoons",
        "provider": "archive",
        "folder_name": "Dibujos Animados",
        "base_query": "collection:(classic_cartoons OR animationandcartoons)",
        "quick_genres": ["Clásicos", "Superhéroes", "Comedia", "Animación en Español"],
        "subgenres": {
            "Clásicos": "collection:(classic_cartoons)",
            "Superhéroes": 'collection:(classic_cartoons OR animationandcartoons) AND ("superman" OR "batman" OR "hero")',
            "Comedia": 'collection:(classic_cartoons OR animationandcartoons) AND (subject:"comedy" OR "looney" OR "popeye")',
            "Cortos Animados": "collection:(animationandcartoons)",
            "Animación en Español": 'collection:(animationandcartoons OR classic_cartoons) AND (language:(Spanish OR spa) OR "español" OR "latino")',
        },
    },
    "🌍 Documentales y Ciencia": {
        "id": "documentaries",
        "provider": "archive",
        "folder_name": "Documentales",
        "base_query": 'collection:(documentaries OR nasa OR prelinger)',
        "quick_genres": ["Populares", "Espacio (NASA)", "Historia", "Ciencia", "En Español"],
        "subgenres": {
            "Populares": "collection:(documentaries)",
            "Espacio (NASA)": "collection:(nasa)",
            "Historia": 'collection:(documentaries OR prelinger) AND (subject:"history" OR subject:"war" OR subject:"historical")',
            "Ciencia": 'collection:(documentaries OR nasa) AND (subject:"science" OR subject:"technology" OR subject:"physics")',
            "Naturaleza": 'collection:(documentaries) AND (subject:"nature" OR subject:"wildlife" OR subject:"ocean")',
            "En Español": 'collection:(documentaries OR movies) AND (language:(Spanish OR spa) OR "documental")',
        },
    },
    "🎓 Cursos y Educación": {
        "id": "education",
        "provider": "archive",
        "folder_name": "Cursos y Educación",
        "base_query": 'collection:(opensource_movies OR academic_conferences_and_lectures)',
        "quick_genres": ["Programación", "Matemáticas", "Idiomas", "Historia", "En Español"],
        "subgenres": {
            "Programación": '(subject:"computer science" OR subject:"programming" OR "python") AND mediatype:movies',
            "Matemáticas": '(subject:"mathematics" OR subject:"physics" OR "calculus") AND mediatype:movies',
            "Idiomas": '(subject:"language" OR "learn spanish" OR "english lesson") AND mediatype:movies',
            "Historia": '(subject:"history lecture" OR "world history") AND mediatype:movies',
            "En Español": '("curso" OR "clase" OR "tutorial") AND (language:(Spanish OR spa) OR "español") AND mediatype:movies',
        },
    },
}

DEFAULT_CATEGORY_NAME = "🎌 Anime (Sub Español)"
