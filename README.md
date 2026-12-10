# 🎌 Anime Downloader Pro - Sub Español

Programa con interfaz gráfica y consola para **descargar animes por género o por nombre**, con soporte automático para **todas las temporadas y películas**, organizadas en subcarpetas en el **lugar especial o disco que tú elijas**.

---

## 🚀 Nuevas Características

- 🎭 **Descarga por Género**: Escoge entre más de 40 géneros (*Acción, Aventuras, Comedia, Romance, Shounen, Seinen, Isekai/Magia, Fantasía, Terror, Sobrenatural, etc.*).
- 🔢 **Control de Cantidad**: Elige cuántos animes de ese género deseas descargar (ejemplo: 3, 5, 10 o los que quieras).
- 🎬 **Temporadas Completas y Películas**: Detecta y descarga automáticamente todas las temporadas (Temporada 1, 2, 3...), películas, OVAs y especiales de la serie.
- 📁 **Lugar Especial Personalizado**: Puedes cambiar la carpeta de destino a cualquier disco o ruta de tu computadora mediante un botón para examinar carpetas.
- 📂 **Organización Jerárquica en Subcarpetas**:
  ```text
  [Tu Carpeta Especial]/
    └── Shingeki no Kyojin/
         ├── Temporada 1/
         │    ├── Shingeki no Kyojin - Cap 01 [Sub Español].mp4
         │    └── ...
         ├── Temporada 2/
         │    ├── Shingeki no Kyojin Season 2 - Cap 01 [Sub Español].mp4
         │    └── ...
         ├── Películas/
         │    ├── Shingeki no Kyojin - Película [Sub Español].mp4
         │    └── ...
         └── OVAs/
              └── ...
  ```
- ⚡ **Descargas Rápidas en MP4**: Conexión directa a servidores de alta velocidad (Mediafire, YourUpload, etc.) con subtítulos en español.
- 🔄 **Reanudación y Anti-duplicados**: Si se corta la conexión continúa donde iba; si un capítulo ya existe en la carpeta, no lo vuelve a descargar.

---

## 🖥️ Cómo Abrir el Programa

### 1. Con Interfaz Gráfica (Ventana de Windows) - ¡Recomendado!
Haz doble clic sobre el archivo:
```text
iniciar_gui.bat
```
Se abrirá una ventana moderna donde puedes:
1. Ver o cambiar la carpeta de destino con el botón **Examinar...**
2. Elegir el **Género** en la lista desplegable.
3. Elegir la **Cantidad de animes**.
4. Activar o desactivar si deseas incluir temporadas extra y películas.
5. Presionar **🚀 Iniciar Descarga de Género Completo**.

### 2. Desde la Consola (Modo Terminal)
Haz doble clic sobre:
```text
iniciar.bat
```
O ejecuta en la terminal:
```powershell
.\.venv\Scripts\python.exe main.py
```

---

## 🛠️ Archivos del Proyecto
* [**`iniciar_gui.bat`**](file:///c:/Users/dsant/Desktop/anime/iniciar_gui.bat): Lanzador de la ventana visual en Windows.
* [**`gui.py`**](file:///c:/Users/dsant/Desktop/anime/gui.py): Código fuente de la interfaz gráfica (Tkinter con tema oscuro).
* [**`iniciar.bat`**](file:///c:/Users/dsant/Desktop/anime/iniciar.bat): Lanzador de la consola interactiva.
* [**`main.py`**](file:///c:/Users/dsant/Desktop/anime/main.py): Código fuente de la versión consola.
* [**`scrapers.py`**](file:///c:/Users/dsant/Desktop/anime/scrapers.py): Módulo de búsqueda por género, franquicias y enlaces MP4.
* [**`downloader.py`**](file:///c:/Users/dsant/Desktop/anime/downloader.py): Gestor de descargas con reanudación y reporte de progreso.
