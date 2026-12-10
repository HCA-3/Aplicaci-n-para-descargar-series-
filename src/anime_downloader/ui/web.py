#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Interfaz Web Moderna para Anime Downloader Pro.
Diseño de panel de control en 2 columnas con actualizaciones en tiempo real (SSE),
selector nativo de carpetas de Windows, descarga por género, búsqueda individual y franquicias.
"""

import os
import sys
import json
import time
import queue
import threading
import webbrowser
from flask import Flask, render_template_string, request, jsonify, Response

from anime_downloader.config import ANIME_GENRES, DEFAULT_DOWNLOADS_DIR
from anime_downloader.core.downloader import download_file, sanitize_filename
from anime_downloader.core.security import SecurityError, validate_safe_directory
from anime_downloader.providers.service import UnifiedAnimeService, classify_anime_subfolder

app = Flask(__name__)
service = UnifiedAnimeService()


@app.after_request
def apply_security_headers(response):
    """Aplica cabeceras de seguridad HTTP defensivas en la interfaz web local."""
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response

# Estado global
app_state = {
    'destination_dir': str(DEFAULT_DOWNLOADS_DIR),
    'is_downloading': False,
    'stop_requested': False,
    'current_anime': '',
    'current_ep': 'Ninguna descarga activa en este momento.',
    'overall_status': 'Listo para comenzar.',
    'progress_pct': 0,
    'mb_down': 0,
    'mb_total': 0,
    'logs': []
}

log_queue = queue.Queue()


def add_log(msg):
    timestamp = time.strftime("%H:%M:%S")
    entry = f"[{timestamp}] {msg}"
    app_state['logs'].append(entry)
    if len(app_state['logs']) > 300:
        app_state['logs'].pop(0)
    log_queue.put(entry)


HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>🎌 Anime Downloader Pro - Sub Español</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet">
    <style>
        body { font-family: 'Plus Jakarta Sans', sans-serif; }
        ::-webkit-scrollbar { width: 6px; height: 6px; }
        ::-webkit-scrollbar-track { background: #11111b; }
        ::-webkit-scrollbar-thumb { background: #313244; border-radius: 4px; }
        ::-webkit-scrollbar-thumb:hover { background: #89b4fa; }
    </style>
</head>
<body class="bg-[#11111b] text-[#cdd6f4] min-h-screen p-4 md:p-6">
    <div class="max-w-6xl mx-auto space-y-5">
        
        <!-- Header -->
        <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 bg-[#181825] border border-[#313244] rounded-2xl px-6 py-4 shadow-lg">
            <div>
                <h1 class="text-2xl md:text-3xl font-extrabold text-[#89b4fa] flex items-center gap-3">
                    <span>🎌</span> Anime Downloader Pro
                </h1>
                <p class="text-xs md:text-sm text-[#a6adc8] mt-0.5">
                    Subtitulado en Español • Descarga por Género, Franquicias Completas y Organización Automática
                </p>
            </div>
            <div class="flex items-center gap-2 self-start sm:self-auto">
                <span class="px-3.5 py-1.5 bg-[#1e1e2e] border border-[#313244] text-xs font-bold rounded-full text-[#a6e3a1] flex items-center gap-2">
                    <span class="w-2 h-2 rounded-full bg-[#a6e3a1] animate-pulse"></span>
                    Servidores MP4 Activos
                </span>
            </div>
        </div>

        <!-- Carpeta Especial de Destino -->
        <div class="bg-[#1e1e2e] border border-[#313244] rounded-2xl p-4 shadow-lg">
            <div class="flex flex-col md:flex-row md:items-center gap-3">
                <label class="text-sm font-bold text-[#89b4fa] whitespace-nowrap flex items-center gap-2">
                    <span>📁</span> Carpeta de Destino:
                </label>
                <input type="text" id="destFolder" value="{{ destination_dir }}" 
                    class="flex-1 bg-[#11111b] border border-[#313244] rounded-xl px-4 py-2 text-sm text-[#cdd6f4] focus:outline-none focus:border-[#89b4fa]">
                <div class="flex flex-wrap gap-2">
                    <button onclick="browseFolder()" class="bg-[#89b4fa] hover:bg-[#b4befe] text-[#11111b] font-bold px-3.5 py-2 rounded-xl text-xs transition flex items-center gap-1.5">
                        📂 Examinar...
                    </button>
                    <button onclick="updateFolder()" class="bg-[#252538] hover:bg-[#313244] border border-[#45475a] text-[#cdd6f4] font-bold px-3.5 py-2 rounded-xl text-xs transition">
                        💾 Guardar Ruta
                    </button>
                    <button onclick="openFolder()" class="bg-[#252538] hover:bg-[#313244] border border-[#45475a] text-[#cdd6f4] font-bold px-3.5 py-2 rounded-xl text-xs transition">
                        ↗ Abrir en Windows
                    </button>
                </div>
            </div>
        </div>

        <!-- Layout Principal de 2 Columnas -->
        <div class="grid grid-cols-1 lg:grid-cols-12 gap-5">
            
            <!-- Columna Izquierda: Pestañas de Selección y Búsqueda (7 cols) -->
            <div class="lg:col-span-7 flex flex-col">
                <!-- Tabs -->
                <div class="flex gap-2 mb-2">
                    <button onclick="switchTab('genre')" id="tabBtnGenre" 
                        class="flex-1 py-2.5 px-4 font-bold text-sm rounded-xl bg-[#89b4fa] text-[#11111b] shadow transition">
                        🎭 Descargar por Género
                    </button>
                    <button onclick="switchTab('search')" id="tabBtnSearch" 
                        class="flex-1 py-2.5 px-4 font-bold text-sm rounded-xl bg-[#1e1e2e] text-[#a6adc8] hover:text-[#cdd6f4] border border-[#313244] transition">
                        🔍 Buscar por Nombre
                    </button>
                </div>

                <!-- Panel 1: Por Género -->
                <div id="tabGenre" class="bg-[#1e1e2e] border border-[#313244] rounded-2xl p-5 shadow-lg space-y-5 flex-1 flex flex-col justify-between">
                    <div class="space-y-4">
                        <div>
                            <label class="block text-xs font-bold uppercase tracking-wider text-[#89b4fa] mb-2">1. Elige el Género de Anime</label>
                            <select id="genreSelect" class="w-full bg-[#11111b] border border-[#313244] rounded-xl px-4 py-2.5 text-sm focus:outline-none focus:border-[#89b4fa]">
                                {% for g in genres %}
                                <option value="{{ g }}">{{ g }}</option>
                                {% endfor %}
                            </select>
                            <div class="flex flex-wrap items-center gap-1.5 mt-2">
                                <span class="text-xs text-[#a6adc8] mr-1">Populares:</span>
                                {% for pop in ['Acción', 'Romance', 'Shounen', 'Fantasía', 'Magia / Isekai', 'Comedia'] %}
                                <button onclick="document.getElementById('genreSelect').value='{{ pop }}'"
                                    class="text-xs px-2.5 py-1 rounded-lg bg-[#252538] hover:bg-[#89b4fa] hover:text-[#11111b] text-[#a6adc8] font-semibold transition">
                                    {{ pop }}
                                </button>
                                {% endfor %}
                            </div>
                        </div>

                        <div>
                            <label class="block text-xs font-bold uppercase tracking-wider text-[#89b4fa] mb-2">2. Cantidad de Series a Descargar</label>
                            <div class="flex items-center gap-3">
                                <input type="number" id="animeCount" value="3" min="1" max="100" 
                                    class="w-24 bg-[#11111b] border border-[#313244] rounded-xl px-3 py-2 text-sm font-bold text-center focus:outline-none focus:border-[#89b4fa]">
                                <span class="text-xs text-[#a6adc8]">Accesos rápidos:</span>
                                {% for n in [1, 3, 5, 10] %}
                                <button onclick="document.getElementById('animeCount').value='{{ n }}'"
                                    class="text-xs px-2.5 py-1.5 rounded-lg bg-[#252538] hover:bg-[#89b4fa] hover:text-[#11111b] text-[#cdd6f4] font-semibold transition">
                                    {{ n }} animes
                                </button>
                                {% endfor %}
                            </div>
                        </div>

                        <div>
                            <label class="block text-xs font-bold uppercase tracking-wider text-[#89b4fa] mb-2">3. Opciones de Franquicia y Organización</label>
                            <div class="bg-[#181825] border border-[#313244] rounded-xl p-3.5 space-y-2.5">
                                <label class="flex items-center gap-3 cursor-pointer">
                                    <input type="checkbox" id="chkSeasons" checked class="w-4 h-4 accent-[#89b4fa] rounded">
                                    <span class="text-sm font-medium">🎬 Descargar todas las temporadas de cada serie (Temporada 1, 2, 3...)</span>
                                </label>
                                <label class="flex items-center gap-3 cursor-pointer">
                                    <input type="checkbox" id="chkMovies" checked class="w-4 h-4 accent-[#89b4fa] rounded">
                                    <span class="text-sm font-medium">🍿 Incluir películas, OVAs y episodios especiales relacionados</span>
                                </label>
                                <p class="text-xs text-[#a6adc8] pt-1 border-t border-[#313244]">
                                    📂 Estructura automática: <code class="text-[#89b4fa]">[Carpeta] / [Anime] / [Temporada 1, Películas...]</code>
                                </p>
                            </div>
                        </div>
                    </div>

                    <button id="btnStartGenre" onclick="startGenreDownload()" 
                        class="w-full bg-[#a6e3a1] hover:bg-[#94e2d5] disabled:opacity-40 text-[#11111b] font-extrabold py-3.5 rounded-xl shadow transition flex items-center justify-center gap-2 text-sm mt-4">
                        <span>🚀</span> Iniciar Descarga del Género Seleccionado
                    </button>
                </div>

                <!-- Panel 2: Búsqueda Individual -->
                <div id="tabSearch" class="hidden bg-[#1e1e2e] border border-[#313244] rounded-2xl p-5 shadow-lg space-y-4 flex-1 flex flex-col justify-between">
                    <div class="space-y-4">
                        <div>
                            <label class="block text-xs font-bold uppercase tracking-wider text-[#89b4fa] mb-2">1. Buscar Anime por Nombre</label>
                            <div class="flex gap-2">
                                <input type="text" id="queryInput" placeholder="Ej: Solo Leveling, Dandadan, Naruto, One Piece..." 
                                    class="flex-1 bg-[#11111b] border border-[#313244] rounded-xl px-4 py-2.5 text-sm focus:outline-none focus:border-[#89b4fa]"
                                    onkeydown="if(event.key === 'Enter') searchAnime()">
                                <button onclick="searchAnime()" class="bg-[#89b4fa] hover:bg-[#b4befe] text-[#11111b] font-bold px-5 py-2.5 rounded-xl text-sm transition">
                                    🔍 Buscar
                                </button>
                            </div>
                        </div>

                        <div>
                            <label class="block text-xs font-bold uppercase tracking-wider text-[#89b4fa] mb-1.5">2. Resultados Encontrados</label>
                            <div id="searchResults" class="h-44 overflow-y-auto space-y-1.5 border border-[#313244] rounded-xl p-2.5 bg-[#11111b]">
                                <p class="text-xs text-[#a6adc8] text-center py-12">Escribe el nombre de un anime y presiona Buscar.</p>
                            </div>
                        </div>

                        <div id="singleOptions" class="bg-[#181825] border border-[#313244] rounded-xl p-3.5 space-y-3">
                            <p id="singleSelectedTitle" class="text-xs font-bold text-[#a6adc8]">Selecciona un anime de la lista superior.</p>
                            
                            <label class="flex items-center gap-2.5 cursor-pointer">
                                <input type="checkbox" id="chkSingleFranchise" class="w-4 h-4 accent-[#89b4fa] rounded">
                                <span class="text-xs font-medium text-[#cdd6f4]">🎬 Descargar franquicia completa (todas las temporadas, películas y OVAs)</span>
                            </label>

                            <div class="flex flex-wrap items-center gap-2 pt-1">
                                <label class="text-xs font-semibold text-[#cdd6f4]">Capítulos:</label>
                                <input type="text" id="singleEpInput" value="Todos" 
                                    class="w-24 bg-[#11111b] border border-[#313244] rounded-lg px-2.5 py-1 text-xs font-bold text-center">
                                {% for ep_p in ['Todos', 'Ultimo', '1-12', '1'] %}
                                <button onclick="document.getElementById('singleEpInput').value='{{ ep_p }}'"
                                    class="text-[11px] px-2 py-1 rounded bg-[#252538] hover:bg-[#89b4fa] hover:text-[#11111b] text-[#a6adc8] font-semibold transition">
                                    {{ ep_p }}
                                </button>
                                {% endfor %}
                            </div>
                        </div>
                    </div>

                    <button id="btnStartSingle" onclick="startSingleDownload()" disabled
                        class="w-full bg-[#a6e3a1] hover:bg-[#94e2d5] disabled:opacity-40 text-[#11111b] font-extrabold py-3.5 rounded-xl shadow transition flex items-center justify-center gap-2 text-sm mt-3">
                        <span>⬇</span> Descargar Anime Seleccionado
                    </button>
                </div>
            </div>

            <!-- Columna Derecha: Progreso y Registro en Vivo (5 cols) -->
            <div class="lg:col-span-5 flex flex-col gap-5">
                
                <!-- Panel de Estado y Progreso -->
                <div class="bg-[#1e1e2e] border border-[#313244] rounded-2xl p-5 shadow-lg space-y-3">
                    <div class="flex justify-between items-center">
                        <span class="text-xs font-bold uppercase tracking-wider text-[#89b4fa]">📊 Progreso de Descarga</span>
                        <span id="progressText" class="text-xs font-extrabold text-[#cdd6f4] bg-[#252538] px-2.5 py-1 rounded-lg">0%</span>
                    </div>
                    
                    <p id="overallStatus" class="text-sm font-bold text-[#cdd6f4]">Estado: Listo para comenzar.</p>
                    <p id="currentEpStatus" class="text-xs text-[#a6adc8] min-h-[16px]">Ninguna descarga activa en este momento.</p>

                    <div class="w-full bg-[#11111b] rounded-full h-4 overflow-hidden border border-[#313244]">
                        <div id="progressBar" class="bg-gradient-to-r from-[#89b4fa] to-[#a6e3a1] h-full rounded-full w-0 transition-all duration-300"></div>
                    </div>

                    <button id="btnStop" onclick="stopDownload()" disabled
                        class="w-full bg-[#f38ba8] hover:bg-[#eba0ac] text-[#11111b] font-extrabold py-2.5 rounded-xl disabled:opacity-30 transition text-xs mt-2">
                        ⏹ Detener Descarga en Curso
                    </button>
                </div>

                <!-- Consola de Logs en Vivo -->
                <div class="bg-[#1e1e2e] border border-[#313244] rounded-2xl p-4 shadow-lg flex-1 flex flex-col">
                    <div class="flex justify-between items-center mb-2.5">
                        <span class="text-xs font-bold text-[#89b4fa] uppercase tracking-wider">📝 Registro de Actividad en Vivo</span>
                        <button onclick="document.getElementById('logContainer').innerHTML=''" 
                            class="text-xs px-2.5 py-1 rounded-lg bg-[#252538] hover:bg-[#313244] text-[#a6adc8]">
                            🗑 Limpiar
                        </button>
                    </div>
                    <div id="logContainer" class="font-mono text-xs text-[#cdd6f4] h-72 lg:flex-1 overflow-y-auto space-y-1 bg-[#11111b] p-3.5 rounded-xl border border-[#313244]"></div>
                </div>

            </div>
        </div>
    </div>

    <script>
        function switchTab(tab) {
            if (tab === 'genre') {
                document.getElementById('tabGenre').classList.remove('hidden');
                document.getElementById('tabSearch').classList.add('hidden');
                document.getElementById('tabBtnGenre').className = 'flex-1 py-2.5 px-4 font-bold text-sm rounded-xl bg-[#89b4fa] text-[#11111b] shadow transition';
                document.getElementById('tabBtnSearch').className = 'flex-1 py-2.5 px-4 font-bold text-sm rounded-xl bg-[#1e1e2e] text-[#a6adc8] hover:text-[#cdd6f4] border border-[#313244] transition';
            } else {
                document.getElementById('tabGenre').classList.add('hidden');
                document.getElementById('tabSearch').classList.remove('hidden');
                document.getElementById('tabBtnSearch').className = 'flex-1 py-2.5 px-4 font-bold text-sm rounded-xl bg-[#89b4fa] text-[#11111b] shadow transition';
                document.getElementById('tabBtnGenre').className = 'flex-1 py-2.5 px-4 font-bold text-sm rounded-xl bg-[#1e1e2e] text-[#a6adc8] hover:text-[#cdd6f4] border border-[#313244] transition';
            }
        }

        function appendLog(text) {
            const container = document.getElementById('logContainer');
            const p = document.createElement('div');
            if (text.includes('✔') || text.includes('🎉')) p.className = 'text-[#a6e3a1]';
            else if (text.includes('✗') || text.includes('Error')) p.className = 'text-[#f38ba8]';
            else if (text.includes('⚠️') || text.includes('⏹')) p.className = 'text-[#f9e2af]';
            else if (text.includes('🚀') || text.includes('🎌') || text.includes('📂')) p.className = 'text-[#89b4fa]';
            p.textContent = text;
            container.appendChild(p);
            container.scrollTop = container.scrollHeight;
        }

        async function browseFolder() {
            const res = await fetch('/api/browse_folder', {method: 'POST'});
            const data = await res.json();
            if (data.success && data.folder) {
                document.getElementById('destFolder').value = data.folder;
            }
        }

        async function updateFolder() {
            const path = document.getElementById('destFolder').value;
            const res = await fetch('/api/set_folder', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({folder: path})
            });
            const data = await res.json();
            if (data.folder) document.getElementById('destFolder').value = data.folder;
        }

        async function openFolder() {
            await fetch('/api/open_folder', {method: 'POST'});
        }

        async function startGenreDownload() {
            const genre = document.getElementById('genreSelect').value;
            const count = parseInt(document.getElementById('animeCount').value) || 3;
            const seasons = document.getElementById('chkSeasons').checked;
            const movies = document.getElementById('chkMovies').checked;

            document.getElementById('btnStartGenre').disabled = true;
            document.getElementById('btnStop').disabled = false;

            await fetch('/api/start_genre', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({genre, count, seasons, movies})
            });
        }

        async function stopDownload() {
            await fetch('/api/stop', {method: 'POST'});
        }

        let selectedAnimeData = null;
        async function searchAnime() {
            const query = document.getElementById('queryInput').value.trim();
            if(!query) return;

            const resDiv = document.getElementById('searchResults');
            resDiv.innerHTML = '<p class="text-xs text-[#89b4fa] py-8 text-center animate-pulse">🔎 Buscando en servidores...</p>';

            const res = await fetch('/api/search?q=' + encodeURIComponent(query));
            const items = await res.json();

            if(!items.length) {
                resDiv.innerHTML = '<p class="text-xs text-[#f38ba8] py-8 text-center">✗ No se encontraron resultados.</p>';
                return;
            }

            resDiv.innerHTML = '';
            items.forEach((item) => {
                const btn = document.createElement('button');
                btn.className = 'w-full text-left p-2.5 rounded-lg bg-[#181825] hover:bg-[#252538] transition flex items-center justify-between text-xs border border-[#313244] hover:border-[#89b4fa]';
                const leftSpan = document.createElement('span');
                const srcStrong = document.createElement('strong');
                srcStrong.className = 'text-[#89b4fa]';
                srcStrong.textContent = '[' + (item.source || 'Web') + '] ';
                leftSpan.appendChild(srcStrong);
                leftSpan.appendChild(document.createTextNode(item.title || ''));
                const rightSpan = document.createElement('span');
                rightSpan.className = 'text-[#a6e3a1] font-semibold';
                rightSpan.textContent = 'Elegir →';
                btn.appendChild(leftSpan);
                btn.appendChild(rightSpan);
                btn.onclick = () => selectAnime(item);
                resDiv.appendChild(btn);
            });
        }

        async function selectAnime(item) {
            selectedAnimeData = item;
            document.getElementById('singleSelectedTitle').textContent = '⏳ Consultando episodios de ' + item.title + '...';
            document.getElementById('singleSelectedTitle').className = 'text-xs font-bold text-[#89b4fa]';
            document.getElementById('btnStartSingle').disabled = true;

            const res = await fetch('/api/get_episodes', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({anime: item})
            });
            const data = await res.json();
            document.getElementById('singleSelectedTitle').textContent = `✔ ${item.title} • ${data.episodes.length} capítulo(s) disponibles`;
            document.getElementById('singleSelectedTitle').className = 'text-xs font-bold text-[#a6e3a1]';
            document.getElementById('btnStartSingle').disabled = false;
        }

        async function startSingleDownload() {
            if(!selectedAnimeData) return;
            const epsChoice = document.getElementById('singleEpInput').value.trim();
            const franchise = document.getElementById('chkSingleFranchise').checked;

            document.getElementById('btnStartSingle').disabled = true;
            document.getElementById('btnStop').disabled = false;

            const res = await fetch('/api/start_single', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({anime: selectedAnimeData, choice: epsChoice, franchise: franchise})
            });
            const data = await res.json();
            if (!data.success && data.message) {
                alert(data.message);
                document.getElementById('btnStartSingle').disabled = false;
            }
        }

        // EventSource para logs y estado en tiempo real
        const evtSource = new EventSource("/api/events");
        evtSource.onmessage = function(event) {
            const data = JSON.parse(event.data);
            if(data.log) {
                appendLog(data.log);
            }
            if(data.status) {
                document.getElementById('overallStatus').textContent = 'Estado: ' + data.status.overall_status;
                document.getElementById('currentEpStatus').textContent = data.status.current_ep;
                const pct = Math.round(data.status.progress_pct || 0);
                document.getElementById('progressBar').style.width = pct + '%';
                document.getElementById('progressText').textContent = pct + '% (' + (data.status.mb_down || 0).toFixed(1) + ' / ' + (data.status.mb_total || 0).toFixed(1) + ' MB)';
                
                document.getElementById('btnStartGenre').disabled = data.status.is_downloading;
                if (selectedAnimeData) {
                    document.getElementById('btnStartSingle').disabled = data.status.is_downloading;
                }
                document.getElementById('btnStop').disabled = !data.status.is_downloading;
            }
        };
    </script>
</body>
</html>
"""


@app.route('/')
def index():
    genres = sorted(list(ANIME_GENRES.keys()))
    return render_template_string(HTML_TEMPLATE, genres=genres, destination_dir=app_state['destination_dir'])


@app.route('/api/browse_folder', methods=['POST'])
def browse_folder():
    try:
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        root.attributes('-topmost', True)
        selected = filedialog.askdirectory(
            initialdir=app_state['destination_dir'],
            title="Selecciona la carpeta donde guardar los animes"
        )
        root.destroy()
        if selected:
            os.makedirs(selected, exist_ok=True)
            app_state['destination_dir'] = os.path.abspath(selected)
            add_log(f"📁 Carpeta de destino actualizada a: {app_state['destination_dir']}")
            return jsonify({'success': True, 'folder': app_state['destination_dir']})
    except Exception as e:
        add_log(f"⚠️ No se pudo abrir el selector nativo: {e}")
    return jsonify({'success': False})


@app.route('/api/set_folder', methods=['POST'])
def set_folder():
    data = request.json or {}
    folder = data.get('folder', '').strip()
    if folder:
        try:
            safe_dir = validate_safe_directory(folder)
        except SecurityError as exc:
            add_log(f"🛡️ [Seguridad] {exc}")
            return jsonify({'success': False, 'message': str(exc)}), 400
        os.makedirs(safe_dir, exist_ok=True)
        app_state['destination_dir'] = safe_dir
        add_log(f"📁 Carpeta de destino actualizada a: {app_state['destination_dir']}")
        return jsonify({'success': True, 'folder': app_state['destination_dir']})
    return jsonify({'success': False, 'message': 'Ruta vacía'})


@app.route('/api/open_folder', methods=['POST'])
def open_folder():
    folder = app_state['destination_dir']
    os.makedirs(folder, exist_ok=True)
    if sys.platform == 'win32':
        os.startfile(folder)
    return jsonify({'success': True})


@app.route('/api/search')
def search():
    q = request.args.get('q', '').strip()
    results = service.search(q) if q else []
    return jsonify(results)


@app.route('/api/get_episodes', methods=['POST'])
def get_episodes():
    data = request.json or {}
    anime = data.get('anime', {})
    episodes = service.get_episodes(anime) if anime else []
    return jsonify({'episodes': episodes})


@app.route('/api/stop', methods=['POST'])
def stop():
    app_state['stop_requested'] = True
    add_log("⚠️ Solicitud de detención recibida. Cancelando transferencia activa...")
    return jsonify({'success': True})


def _download_episodes_worker(f_item, episodes, target_folder):
    title = f_item['title']
    for ep_num in episodes:
        if app_state['stop_requested']:
            break

        filename = f"{sanitize_filename(title)} - Cap {ep_num:02d} [Sub Español].mp4"
        dest_file = os.path.join(target_folder, filename)

        if os.path.exists(dest_file) and os.path.getsize(dest_file) > 1024 * 1024:
            add_log(f"   ✓ Ya existe: {filename}")
            continue

        app_state['current_ep'] = f"Obteniendo enlace: {title} - Cap {ep_num}..."
        link_info = service.resolve_download_url(f_item, ep_num)

        if not link_info:
            add_log(f"   ✗ Sin enlace directo para Cap {ep_num} ({title}).")
            continue

        direct_url, server_name, req_headers = link_info
        add_log(f"   ⬇ Descargando Cap {ep_num:02d} desde {server_name}...")

        class WebProgress:
            def update(self, task_id=None, total=None, completed=0):
                if total and total > 0:
                    app_state['progress_pct'] = (completed / total) * 100
                    app_state['mb_down'] = completed / (1024 * 1024)
                    app_state['mb_total'] = total / (1024 * 1024)
                    app_state['current_ep'] = (
                        f"Capítulo {ep_num:02d}: {app_state['progress_pct']:.1f}% "
                        f"({app_state['mb_down']:.1f} / {app_state['mb_total']:.1f} MB)"
                    )

        ok = download_file(
            direct_url, dest_file, custom_headers=req_headers,
            progress=WebProgress(), task_id=1,
            should_stop=lambda: app_state['stop_requested'],
            base_dir=app_state['destination_dir'],
            security_callback=add_log
        )
        if ok:
            add_log(f"   ✔ Guardado: {filename}")
        elif not app_state['stop_requested']:
            add_log(f"   ✗ Error al descargar {filename}.")


@app.route('/api/start_genre', methods=['POST'])
def start_genre():
    if app_state['is_downloading']:
        return jsonify({'success': False, 'message': 'Ya hay una descarga en curso.'})

    data = request.json or {}
    genre = data.get('genre', 'Acción')
    count = int(data.get('count', 3))
    seasons = bool(data.get('seasons', True))
    movies = bool(data.get('movies', True))

    app_state['is_downloading'] = True
    app_state['stop_requested'] = False
    app_state['progress_pct'] = 0

    def worker():
        try:
            add_log(f"🚀 INICIANDO DESCARGA POR GÉNERO: {genre.upper()} ({count} series)")
            app_state['overall_status'] = f"Buscando los {count} mejores animes de {genre}..."

            code = ANIME_GENRES.get(genre, genre.lower())
            animes = service.get_by_genre(code, limit=count)

            if not animes:
                add_log(f"✗ No se encontraron animes para '{genre}'.")
                return

            dest_root = app_state['destination_dir']

            for anime_idx, base_anime in enumerate(animes, 1):
                if app_state['stop_requested']:
                    break

                franchise_name = base_anime['title']
                safe_franchise = sanitize_filename(franchise_name)
                franchise_dir = os.path.join(dest_root, safe_franchise)
                os.makedirs(franchise_dir, exist_ok=True)

                app_state['overall_status'] = f"[{anime_idx}/{len(animes)}] {franchise_name}"
                add_log(f"[{anime_idx}/{len(animes)}] 🎌 Procesando Franquicia: {franchise_name}")

                franchise_items = service.get_franchise(base_anime['slug'], franchise_name) if (seasons or movies) else [base_anime]

                for f_item in franchise_items:
                    if app_state['stop_requested']:
                        break

                    title = f_item['title']
                    item_type = f_item.get('type', 'TV')

                    is_movie_or_ova = any(k in item_type.lower() for k in ['película', 'pelicula', 'ova', 'especial'])
                    if is_movie_or_ova and not movies:
                        continue
                    if not is_movie_or_ova and not f_item.get('is_main', False) and not seasons:
                        continue

                    subfolder = classify_anime_subfolder(title, item_type)
                    target_folder = os.path.join(franchise_dir, subfolder)
                    os.makedirs(target_folder, exist_ok=True)

                    add_log(f"📂 Guardando en: {safe_franchise}/{subfolder}/")
                    episodes = service.get_episodes(f_item)
                    _download_episodes_worker(f_item, episodes, target_folder)

            if app_state['stop_requested']:
                add_log("⏹ Descarga detenida por el usuario.")
            else:
                add_log("🎉 Proceso completado con éxito.")
        finally:
            app_state['is_downloading'] = False
            app_state['overall_status'] = "Detenido por el usuario." if app_state['stop_requested'] else "Descargas finalizadas."
            app_state['progress_pct'] = 0 if app_state['stop_requested'] else 100

    threading.Thread(target=worker, daemon=True).start()
    return jsonify({'success': True})


@app.route('/api/start_single', methods=['POST'])
def start_single():
    if app_state['is_downloading']:
        return jsonify({'success': False, 'message': 'Ya hay una descarga en curso.'})

    data = request.json or {}
    anime_item = data.get('anime')
    choice_str = (data.get('choice') or 'todos').strip().lower()
    include_franchise = bool(data.get('franchise', False))

    if not anime_item:
        return jsonify({'success': False, 'message': 'No se seleccionó ningún anime.'})

    all_eps = service.get_episodes(anime_item)
    to_download = []

    if not include_franchise:
        if choice_str in ['todos', 'all', 'a', '']:
            to_download = all_eps
        elif choice_str in ['ultimo', 'último', 'u']:
            to_download = [all_eps[-1]] if all_eps else [1]
        elif '-' in choice_str:
            try:
                s, e = map(int, choice_str.split('-'))
                to_download = [ep for ep in all_eps if s <= ep <= e]
            except ValueError:
                return jsonify({'success': False, 'message': 'Rango inválido. Usa ej: 1-12'})
        else:
            try:
                ep_single = int(choice_str)
                to_download = [ep_single]
            except ValueError:
                return jsonify({'success': False, 'message': 'Opción de capítulos no válida.'})

    app_state['is_downloading'] = True
    app_state['stop_requested'] = False
    app_state['progress_pct'] = 0

    def worker():
        try:
            anime_title = anime_item['title']
            safe_franchise = sanitize_filename(anime_title)
            franchise_dir = os.path.join(app_state['destination_dir'], safe_franchise)
            os.makedirs(franchise_dir, exist_ok=True)

            app_state['overall_status'] = f"Descargando: {anime_title}"
            add_log(f"🚀 INICIANDO DESCARGA: {anime_title}")

            if include_franchise:
                franchise_items = service.get_franchise(anime_item['slug'], anime_title)
                for f_item in franchise_items:
                    if app_state['stop_requested']:
                        break
                    t = f_item['title']
                    i_type = f_item.get('type', 'TV')
                    subfolder = classify_anime_subfolder(t, i_type)
                    target_folder = os.path.join(franchise_dir, subfolder)
                    os.makedirs(target_folder, exist_ok=True)
                    eps = service.get_episodes(f_item)
                    add_log(f"📂 {t} ➔ {safe_franchise}/{subfolder}/ ({len(eps)} caps)")
                    _download_episodes_worker(f_item, eps, target_folder)
            else:
                subfolder = classify_anime_subfolder(anime_title)
                target_folder = os.path.join(franchise_dir, subfolder)
                os.makedirs(target_folder, exist_ok=True)
                add_log(f"📂 Guardando en: {safe_franchise}/{subfolder}/")
                _download_episodes_worker(anime_item, to_download, target_folder)

            if app_state['stop_requested']:
                add_log("⏹ Descarga detenida por el usuario.")
            else:
                add_log("🎉 Descarga individual completada con éxito.")
        finally:
            app_state['is_downloading'] = False
            app_state['overall_status'] = "Detenido por el usuario." if app_state['stop_requested'] else "Descarga finalizada."
            app_state['progress_pct'] = 0 if app_state['stop_requested'] else 100

    threading.Thread(target=worker, daemon=True).start()
    return jsonify({'success': True})


@app.route('/api/events')
def events():
    def gen():
        while True:
            while not log_queue.empty():
                log_entry = log_queue.get_nowait()
                yield f"data: {json.dumps({'log': log_entry})}\n\n"

            status_data = {
                'overall_status': app_state['overall_status'],
                'current_ep': app_state['current_ep'],
                'progress_pct': app_state['progress_pct'],
                'mb_down': app_state['mb_down'],
                'mb_total': app_state['mb_total'],
                'is_downloading': app_state['is_downloading']
            }
            yield f"data: {json.dumps({'status': status_data})}\n\n"
            time.sleep(0.4)

    return Response(gen(), mimetype="text/event-stream")


def main():
    port = 5000
    url = f"http://127.0.0.1:{port}"
    add_log("✨ Servidor Web iniciado. Selecciona un género o busca un anime para comenzar.")
    print(f"Iniciando Anime Downloader Web UI en {url}...")

    threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    app.run(host="127.0.0.1", port=port, debug=False)


if __name__ == "__main__":
    main()
