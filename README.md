# 🎬 Series & Anime Downloader Pro — Multi-Categoría

Aplicación de escritorio en Python con **Agente IA Organizador** y **Seguridad Defensiva (AppSec)** para descargar, verificar y organizar series, películas, caricaturas, documentales, cursos educativos y anime desde múltiples proveedores (**JKAnime**, **TioAnime**, **AnimeFLV** e **Internet Archive**), con respaldo universal mediante `yt-dlp`.

---

## ✨ Características Principales

- 🖥️ **Interfaz de Escritorio Moderna e Interactiva (Tkinter)**:
  - **8 Temas de Color en Vivo (`🎨`) + Color de Acento Personalizado (`🖌`)**: Cambia al instante entre *Catppuccin Mocha*, *Cyberpunk Neón*, *Tokyo Night*, *Drácula Púrpura*, *Esmeralda Hacker*, *Atardecer Anime*, *Sakura Claro* y *Blanco Minimal* con persistencia automática.
  - **Pestaña `⚙️ Ajustes` + Multi-Idioma en Vivo (`🌐`)**: Cambia el idioma de la interfaz al instante entre **🇪🇸 Español**, **🇺🇸 English** y **🇧🇷 Português**, y configura descargas simultáneas, portadas automáticas, revisión al inicio, organización por género/categoría, validación estricta MP4, límites máximos de archivo/disco, restablecimiento a valores por defecto y limpieza de capítulos vistos.
  - **Almacenamiento Multi-Disco / Memorias USB (`💾 Discos / Memorias`)**: Vincula múltiples discos externos, memorias USB o carpetas con detección automática de unidades en Windows, índice global anti-duplicados (funciona incluso cuando una memoria USB está desconectada), biblioteca unificada y cambio automático de disco cuando el actual se queda sin espacio.
  - **Interacción fluida**: Tooltips contextuales, notificaciones Toast, filtros instantáneos en Biblioteca y Registro en Vivo, atajos de teclado (`Ctrl+F`, `Ctrl+T`, `Ctrl+,`, `Ctrl+L`, `F5`) y pestañas para **🎭 Categorías**, **🔍 Buscar**, **📺 Biblioteca**, **🤖 Agente IA** y **⚙️ Ajustes**.
  - **Barras de carga individuales** por capítulo con velocímetro (`MB/s`), tiempo restante (`ETA`) y cancelación instantánea.
  - **Descargas paralelas multi-hilo** configurables (1 a 4 capítulos simultáneos).
- 🤖 **Agente Inteligente Organizador y Anti-Duplicados**:
  - Clasificador Naive Bayes + Fuzzy Matching + alias de franquicias (Romaji / Inglés / Español).
  - Separación automática por **`[Género] / [Franquicia] / [Temporada X | Películas | OVAs | Especiales]`**.
  - Prevención de duplicados por número de capítulo, similitud entre géneros y huella digital rápida **SHA-256**.
  - **Revisión de capítulos faltantes (`🔍 Revisar Capítulos`)** con failover multi-proveedor y verificación de integridad `.mp4`.
  - Recomendador de animes según los géneros más frecuentes en tu biblioteca.
- 📺 **Mi Biblioteca**:
  - Inventario automático al iniciar, descarga de portadas (`cover.jpg`), reproducción directa y seguimiento de capítulos vistos.
- 🌐 **Catálogo Multi-Categoría y Multi-Proveedor**:
  - **🎌 Anime (Sub Español)**: *JKAnime*, *TioAnime* y *AnimeFLV* (40+ géneros, franquicias completas, extractores directos + `yt-dlp`).
  - **📺 Series de TV Clásicas, 🎬 Cine y Películas, 🎞️ Dibujos Animados, 🌍 Documentales y Ciencia (NASA/Historia) y 🎓 Cursos Educativos**: Integración directa con la API oficial de **Internet Archive (`archive.org`)** con descargas directas legales en MP4.
- 🛡️ **Seguridad de Descargas (AppSec)**:
  - **Anti-SSRF y Redirecciones Seguras**: Validación estricta de esquemas (`http`/`https`) y resolución DNS en cada salto HTTP bloqueando `localhost`, metadatos e IPs privadas/LAN.
  - **Verificación TLS Estricta**: Certificados validados tanto en descargas HTTP (`verify=True`) como en `yt-dlp` (`nocheckcertificate=False`, `ignoreconfig=True`, `noplaylist=True`).
  - **Inspección de Magic Bytes y Anti-Malware**: Bloquea ejecutables (`.exe`/PE, ELF, Mach-O, MSI), scripts, HTML, ZIP y PDF disfrazados de `.mp4` o `cover.jpg` desde el primer bloque descargado.
  - **Confinamiento de Rutas (Anti Path Traversal)**: Bloquea `..`, enlaces simbólicos, spoofing Unicode (RLO `U+202E`), nombres reservados de Windows y carpetas críticas del sistema.
  - **Protección contra Agotamiento de Disco**: Cuota máxima de archivo (4 GB video / 5 MB portada) y reserva mínima de espacio libre en disco.
  - **Interfaz Web Protegida**: Renderizado DOM seguro contra XSS y cabeceras HTTP defensivas (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`).

---

## 🏗️ Arquitectura del Proyecto

El proyecto sigue una **arquitectura por capas** (`src/` layout), separando configuración, dominio, adaptadores externos, presentación y pruebas:

```text
anime/
├── main.py                              # Punto de entrada único (--gui, --cli, --web)
├── pyproject.toml                       # Metadatos del proyecto y scripts de entrada
├── requirements.txt                     # Dependencias Python
├── README.md                            # Documentación principal
├── documentacion/                       # Documentación oficial en PDF (@HCA-3)
│   ├── Documentacion_Series_Anime_Downloader_Pro_HCA-3.pdf
│   ├── Arquitectura_Series_Anime_Downloader_Pro_HCA-3.pdf
│   ├── generar_pdf.py                   # Generador reproducible del manual PDF
│   ├── generar_arquitectura_pdf.py      # Generador del SAD con diagramas vectoriales
│   └── README.md
├── .gitignore
├── scripts/                             # Lanzadores rápidos para Windows
│   ├── iniciar_gui.bat                  # Inicia la app de escritorio
│   ├── iniciar_cli.bat                  # Inicia el modo consola interactiva
│   └── iniciar_web.bat                  # Inicia la interfaz web local
├── src/
│   └── anime_downloader/
│       ├── __init__.py
│       ├── config.py                    # Rutas base, headers HTTP y catálogo de géneros
│       ├── core/                        # Capa de Dominio y Negocio
│       │   ├── __init__.py
│       │   ├── agent.py                 # Agente IA (Naive Bayes, organizador, anti-duplicados)
│       │   ├── downloader.py            # Motor HTTP/yt-dlp, integridad MP4, velocidad y ETA
│       │   └── security.py              # Controles AppSec (anti-SSRF, path guard, magic bytes, TLS)
│       ├── providers/                   # Capa de Adaptadores de Proveedores Externos
│       │   ├── __init__.py
│       │   ├── extractors.py            # Extractores directos de servidores de video
│       │   ├── internet_archive.py      # Proveedor oficial Internet Archive (Series TV, Cine, Docs, Cursos)
│       │   ├── jkanime.py               # Proveedor JKAnime
│       │   ├── tioanime.py              # Proveedor TioAnime
│       │   ├── animeflv.py              # Proveedor AnimeFLV
│       │   └── service.py               # UnifiedAnimeService (orquestación multi-categoría y failover)
│       └── ui/                          # Capa de Presentación
│           ├── __init__.py
│           ├── desktop.py               # Interfaz de escritorio (Tkinter)
│           ├── i18n.py                  # Internacionalización en vivo (ES / EN / PT)
│           ├── themes.py                # 8 temas de color y acentos personalizados
│           ├── cli.py                   # Interfaz de consola (Rich)
│           └── web.py                   # Interfaz web (Flask + SSE)
└── tests/                               # Pruebas unitarias
    ├── __init__.py
    ├── test_architecture.py
    └── test_security.py
```

---

## 🚀 Instalación y Ejecución

### 1. Instalar dependencias
```powershell
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
```

### 2. Ejecutar la aplicación
- **Aplicación de Escritorio (recomendado)**:
  ```powershell
  .\.venv\Scripts\python.exe main.py
  ```
  O haz doble clic en `scripts/iniciar_gui.bat`.
- **Consola Interactiva**:
  ```powershell
  .\.venv\Scripts\python.exe main.py --cli
  ```
- **Interfaz Web**:
  ```powershell
  .\.venv\Scripts\python.exe main.py --web
  ```

### 3. Ejecutar pruebas unitarias
```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
