"""
Anime Downloader Pro — Paquete principal.
Arquitectura por capas:
- config: Configuración centralizada, rutas y catálogos.
- core: Lógica de negocio (descargador HTTP/yt-dlp y Agente IA organizador).
- providers: Adaptadores de fuentes externas (JKAnime, TioAnime, AnimeFLV) y extractores.
- ui: Interfaces de usuario (Escritorio Tkinter, Consola Rich y Web Flask).
"""

__version__ = "2.0.0"
__app_name__ = "Anime Downloader Pro"
