"""
Módulo de extracción y scraping multi-fuente para anime subtitulado en español.
Coordinado con el Agente Inteligente (AnimeOrganizerAgent) para buscar en JKAnime y TioAnime
todos los capítulos de todas las temporadas, películas, OVAs y especiales,
resolviendo automáticamente diferencias de slugs y probando múltiples servidores MP4.
"""

import re
import json
import base64
import requests
from bs4 import BeautifulSoup
from urllib.parse import quote_plus
from downloader import sanitize_filename
from agent_organizer import AnimeOrganizerAgent

_DEFAULT_AGENT = AnimeOrganizerAgent()

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36',
    'Accept-Language': 'es-ES,es;q=0.9,en;q=0.8',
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
    "Yuri": "yuri"
}


def extract_mediafire_mp4(mf_url, session=None):
    """Extrae el enlace directo de descarga .mp4 desde una página de Mediafire."""
    s = session or requests.Session()
    try:
        r = s.get(mf_url.strip(), headers=HEADERS, timeout=10)
        if r.status_code != 200:
            return None
        soup = BeautifulSoup(r.text, 'html.parser')
        btn = soup.find('a', id='downloadButton')
        if btn and btn.get('href'):
            direct = btn.get('href').strip()
            if direct.startswith('http'):
                return direct
        m = re.search(r'https?://download[^\s"\'<>]+', r.text)
        if m:
            return m.group(0)
    except Exception:
        pass
    return None


def extract_yourupload_mp4(yu_url, referer='https://tioanime.com/', session=None):
    """Extrae el enlace directo de video .mp4 desde YourUpload."""
    s = session or requests.Session()
    req_headers = dict(HEADERS)
    req_headers['Referer'] = referer
    try:
        r = s.get(yu_url.strip(), headers=req_headers, timeout=10)
        if r.status_code != 200:
            return None
        m = re.search(r'file:\s*[\'"]([^\'"]+\.mp4[^\'"]*)[\'"]', r.text)
        if m:
            return m.group(1)
        m2 = re.search(r'property=[\'"]og:video[\'"]\s+content=[\'"]([^\'"]+)[\'"]', r.text)
        if m2:
            return m2.group(1)
        m3 = re.search(r'<source\s+src=[\'"]([^\'"]+\.mp4[^\'"]*)[\'"]', r.text)
        if m3:
            return m3.group(1)
    except Exception:
        pass
    return None


def extract_mp4upload_mp4(embed_url, session=None):
    """Extrae el enlace directo .mp4 desde Mp4upload si está disponible."""
    s = session or requests.Session()
    try:
        r = s.get(embed_url.strip(), headers=HEADERS, timeout=10)
        if r.status_code != 200:
            return None
        m = re.search(r'src:\s*[\'"](https?://[^\'"]+\.mp4[^\'"]*)[\'"]', r.text)
        if m:
            return m.group(1)
        m2 = re.search(r'https?://[^\s"\'<>]+mp4upload\.com[^\s"\'<>]+\.mp4', r.text)
        if m2:
            return m2.group(0)
    except Exception:
        pass
    return None


def extract_streamtape_mp4(st_url, session=None):
    """Extrae el enlace directo de descarga desde Streamtape."""
    s = session or requests.Session()
    try:
        r = s.get(st_url.strip(), headers=HEADERS, timeout=10)
        if r.status_code != 200:
            return None
        # Streamtape construye el enlace con get_video?id=...
        m = re.search(r"document\.getElementById\(['\"]ideoooolink['\"]\)\.innerHTML\s*=\s*['\"]([^'\"]+)['\"]\s*\+\s*\(['\"]([^'\"]+)['\"]\)\.substring\((\d+)\)", r.text)
        if m:
            part1, part2, sub_idx = m.group(1), m.group(2), int(m.group(3))
            raw_link = part1 + part2[sub_idx:]
            if raw_link.startswith("//"):
                return "https:" + raw_link + "&stream=1"
            if raw_link.startswith("/"):
                return "https://streamtape.com" + raw_link + "&stream=1"
        m2 = re.search(r'(//streamtape\.com/get_video\?[^\s"\'<>]+)', r.text)
        if m2:
            return "https:" + m2.group(1)
    except Exception:
        pass
    return None


def extract_jk_desu_mp4(iframe_html_or_url, referer='https://jkanime.net/', session=None):
    """Extrae el stream/video directo desde el reproductor interno de JKAnime (um.php / desu / nozomi)."""
    s = session or requests.Session()
    m_src = re.search(r'src=[\'"](https?://jkanime\.net/[^\'"]+)[\'"]', iframe_html_or_url)
    target_url = m_src.group(1) if m_src else iframe_html_or_url
    if not target_url.startswith('http'):
        return None
    req_headers = dict(HEADERS)
    req_headers['Referer'] = referer
    try:
        r = s.get(target_url, headers=req_headers, timeout=10)
        if r.status_code != 200:
            return None
        m = re.search(r'url:\s*[\'"](https?://[^\'"]+\.mp4[^\'"]*)[\'"]', r.text)
        if m:
            return m.group(1)
        m2 = re.search(r'file:\s*[\'"](https?://[^\'"]+\.mp4[^\'"]*)[\'"]', r.text)
        if m2:
            return m2.group(1)
    except Exception:
        pass
    return None


def classify_anime_subfolder(title, anime_type=""):
    """
    Determina la subcarpeta adecuada según si es una temporada, película, OVA o especial,
    apoyándose en el Agente Inteligente entrenado.
    """
    try:
        return _DEFAULT_AGENT.classify_subfolder(title, anime_type)
    except Exception:
        return "Temporada 1"


class JKAnimeScraper:
    BASE_URL = 'https://jkanime.net'

    def __init__(self, session=None):
        self.session = session or requests.Session()

    @staticmethod
    def _normalize_jk_type(raw_type, title=""):
        rt = (raw_type or "").lower()
        tl = (title or "").lower()
        if 'pelicula' in rt or 'película' in rt or 'movie' in rt or 'movie' in tl or 'película' in tl:
            return 'Película'
        if 'ova' in rt or 'oad' in rt or 'ona' in rt or ' ova' in tl:
            return 'OVA'
        if 'especial' in rt or 'special' in rt or 'specials' in tl:
            return 'Especial'
        return 'TV'

    def search(self, query):
        """Busca animes en JKAnime por nombre o palabras clave (incluyendo temporadas, películas y OVAs)."""
        url = f'{self.BASE_URL}/buscar?q={quote_plus(query)}'
        results = []
        try:
            r = self.session.get(url, headers=HEADERS, timeout=12)
            if r.status_code != 200:
                return results
            soup = BeautifulSoup(r.text, 'html.parser')
            seen_slugs = set()

            items = soup.select('.anime__item, .card')
            for item in items:
                a = item.find('a', href=True)
                if not a:
                    continue
                href = a.get('href', '').strip()
                if self.BASE_URL not in href:
                    continue
                slug = href.strip('/').split('/')[-1]
                if not slug or slug in seen_slugs or slug in ['buscar', 'directorio', 'genero', 'horario']:
                    continue
                seen_slugs.add(slug)

                h5 = item.find(['h5', 'h3', 'h4'])
                title = h5.text.strip() if h5 else a.get('title', slug.replace('-', ' ').title())

                badge = item.find('span', class_=re.compile(r'badge'))
                raw_type = badge.text.strip() if badge else ''
                item_type = self._normalize_jk_type(raw_type, title)

                img = item.find('img')
                img_url = img.get('src', '') if img else ''

                results.append({
                    'title': title,
                    'slug': slug,
                    'jk_slug': slug,
                    'type': item_type,
                    'url': f'{self.BASE_URL}/{slug}/',
                    'image': img_url,
                    'source': 'JKAnime'
                })
        except Exception:
            pass
        return results

    def get_by_genre(self, genre_code, limit=5):
        """Obtiene animes filtrados por género directamente desde JKAnime."""
        animes = []
        seen_slugs = set()
        # Mapeo de géneros especiales en JKAnime
        jk_genre = 'magia' if genre_code == 'magia' else genre_code

        for page in range(1, 8):
            url = f"{self.BASE_URL}/genero/{jk_genre}/{page}/" if page > 1 else f"{self.BASE_URL}/genero/{jk_genre}/"
            try:
                r = self.session.get(url, headers=HEADERS, timeout=10)
                if r.status_code != 200:
                    break
                soup = BeautifulSoup(r.text, 'html.parser')
                cards = soup.select('.card, .anime__item')
                if not cards:
                    break

                added_in_page = 0
                for card in cards:
                    a = card.find('a', href=True)
                    if not a:
                        continue
                    href = a.get('href', '').strip()
                    if self.BASE_URL not in href:
                        continue
                    slug = href.strip('/').split('/')[-1]
                    if not slug or slug in seen_slugs or slug in ['genero', 'directorio', 'buscar']:
                        continue
                    seen_slugs.add(slug)

                    h5 = card.find(['h5', 'h3', 'h4'])
                    title = h5.text.strip() if h5 else slug.replace('-', ' ').title()

                    badge = card.find('span', class_=re.compile(r'badge'))
                    raw_type = badge.text.strip() if badge else 'Serie'
                    item_type = self._normalize_jk_type(raw_type, title)

                    img = card.find('img')
                    img_url = img.get('src', '') if img else ''

                    animes.append({
                        'title': title,
                        'slug': slug,
                        'jk_slug': slug,
                        'type': item_type,
                        'url': f"{self.BASE_URL}/{slug}/",
                        'image': img_url,
                        'source': 'JKAnime'
                    })
                    added_in_page += 1
                    if len(animes) >= limit:
                        break

                if len(animes) >= limit or added_in_page == 0:
                    break
            except Exception:
                break

        return animes

    def get_anime_details(self, slug):
        """
        Obtiene el número total de episodios disponibles en JKAnime.
        Soporta tanto series concluidas ('Episodios: 13') como series en emisión o películas.
        """
        url = f'{self.BASE_URL}/{slug}/'
        total_episodes = 0
        try:
            r = self.session.get(url, headers=HEADERS, timeout=10)
            if r.status_code == 200:
                m = re.search(r'Episodios:?\s*</span>\s*(\d+)', r.text, re.IGNORECASE)
                if not m:
                    m = re.search(r'Episodios:\s*(\d+)', r.text, re.IGNORECASE)
                if m:
                    total_episodes = int(m.group(1))

                # Respaldo para series en emisión donde 'Episodios: 0' o 'Desconocido':
                # buscar los enlaces de episodios o rangos de paginación en la página
                ep_links = re.findall(rf'/{re.escape(slug)}/(\d+)/', r.text)
                if ep_links:
                    max_link_ep = max(int(x) for x in ep_links)
                    if max_link_ep > total_episodes:
                        total_episodes = max_link_ep

                range_matches = re.findall(r'(\d+)\s*-\s*(\d+)\s*</a>', r.text)
                for _, end_ep in range_matches:
                    end_val = int(end_ep)
                    if 1 <= end_val <= 3000 and end_val > total_episodes:
                        total_episodes = end_val
        except Exception:
            pass
        return total_episodes

    def get_franchise(self, base_slug):
        """
        Extrae temporadas, películas, OVAs y especiales enlazados desde la página de JKAnime.
        """
        url = f"{self.BASE_URL}/{base_slug}/"
        franchise = []
        try:
            r = self.session.get(url, headers=HEADERS, timeout=10)
            if r.status_code != 200:
                return franchise

            soup = BeautifulSoup(r.text, 'html.parser')

            # 1. Título y tipo principal
            h_title = (
                soup.select_one('.anime_info h3')
                or soup.select_one('.anime__details__title h3')
                or soup.find('h1')
            )
            if h_title:
                main_title = h_title.text.strip()
            else:
                title_tag = soup.find('title')
                main_title = title_tag.text.split('—')[0].split('-')[0].strip() if title_tag else base_slug.replace('-', ' ').title()

            main_type = 'TV'
            main_genre = ''
            for li in soup.find_all('li'):
                txt_low = li.text.lower()
                if 'tipo:' in txt_low:
                    main_type = self._normalize_jk_type(li.text, main_title)
                elif 'genero' in txt_low or 'género' in txt_low:
                    g_links = [a.text.strip() for a in li.find_all('a') if a.text.strip()]
                    if g_links:
                        main_genre = g_links[0]

            franchise.append({
                'title': main_title,
                'slug': base_slug,
                'jk_slug': base_slug,
                'type': main_type,
                'genre': main_genre,
                'is_main': True,
                'url': url,
                'source': 'JKAnime'
            })
            seen_slugs = {base_slug}

            # 2. Enlaces a secuelas, precuelas, películas, OVAs y especiales en la ficha
            for a in soup.find_all('a', href=True):
                href = a['href'].strip()
                if not href.startswith(self.BASE_URL):
                    continue
                path_parts = [p for p in href.replace(self.BASE_URL, '').strip('/').split('/') if p]
                if len(path_parts) != 1:
                    continue
                rel_slug = path_parts[0]
                if rel_slug in seen_slugs or rel_slug in [
                    'directorio', 'horario', 'buscar', 'guardado', 'historial', 'notificaciones'
                ]:
                    continue

                raw_text = a.text.strip()
                if not raw_text or len(raw_text) < 2:
                    continue

                # JKAnime suele mostrar "Overlord II (Serie)" o "Overlord: Ple Ple Pleiades (Especial)"
                if any(k in raw_text.lower() for k in ['(serie)', '(pelicula)', '(película)', '(ova)', '(especial)', '(ona)']):
                    seen_slugs.add(rel_slug)
                    clean_t = re.sub(r'\s*\((?:serie|pelicula|película|ova|especial|ona)\)\s*$', '', raw_text, flags=re.I).strip()
                    rel_type = self._normalize_jk_type(raw_text, clean_t)
                    franchise.append({
                        'title': clean_t or rel_slug.replace('-', ' ').title(),
                        'slug': rel_slug,
                        'jk_slug': rel_slug,
                        'type': rel_type,
                        'is_main': False,
                        'url': f"{self.BASE_URL}/{rel_slug}/",
                        'source': 'JKAnime'
                    })
        except Exception:
            pass
        return franchise

    def iter_episode_candidates(self, slug, ep_num):
        """
        Generador perezoso (lazy) que entrega los enlaces candidatos de JKAnime
        al instante (empezando por Mediafire en <1s) y solo consulta los servidores
        de respaldo si el servidor anterior falló durante la descarga.
        """
        url = f'{self.BASE_URL}/{slug}/{ep_num}/'
        seen_urls = set()

        try:
            r = self.session.get(url, headers=HEADERS, timeout=10)
            if r.status_code != 200:
                return

            m = re.search(r'var\s+servers\s*=\s*(\[.*?\]);', r.text)
            servers = json.loads(m.group(1)) if m else []

            decoded_servers = []
            for s in servers:
                srv_name = s.get('server', '').lower()
                remote = s.get('remote', '')
                try:
                    dec = base64.b64decode(remote).decode('utf-8', errors='ignore').strip()
                except Exception:
                    dec = remote.strip()
                if dec:
                    decoded_servers.append((srv_name, dec))

            # 1. Mediafire
            for srv_name, dec_url in decoded_servers:
                if srv_name == 'mediafire' or 'mediafire.com' in dec_url.lower():
                    direct = extract_mediafire_mp4(dec_url, self.session)
                    if direct and direct not in seen_urls:
                        seen_urls.add(direct)
                        yield (direct, 'JKAnime (Mediafire)', HEADERS)

            # 2. Enlaces directos en tabla HTML
            soup = BeautifulSoup(r.text, 'html.parser')
            for a in soup.find_all('a', href=True):
                href = a['href'].strip()
                if 'mediafire.com' in href.lower():
                    direct = extract_mediafire_mp4(href, self.session)
                    if direct and direct not in seen_urls:
                        seen_urls.add(direct)
                        yield (direct, 'JKAnime (Mediafire HTML)', HEADERS)

            # 3. YourUpload directo
            for srv_name, dec_url in decoded_servers:
                if srv_name == 'yourupload' or 'yourupload.com' in dec_url.lower():
                    direct = extract_yourupload_mp4(dec_url, referer=url, session=self.session)
                    if direct and direct not in seen_urls:
                        seen_urls.add(direct)
                        yield (direct, 'JKAnime (YourUpload)', {
                            'Referer': 'https://www.yourupload.com/',
                            'User-Agent': HEADERS['User-Agent']
                        })

            # 4. Mp4upload directo
            for srv_name, dec_url in decoded_servers:
                if srv_name == 'mp4upload' or 'mp4upload.com' in dec_url.lower():
                    direct = extract_mp4upload_mp4(dec_url, self.session)
                    if direct and direct not in seen_urls:
                        seen_urls.add(direct)
                        yield (direct, 'JKAnime (Mp4upload)', {
                            'Referer': 'https://www.mp4upload.com/',
                            'User-Agent': HEADERS['User-Agent']
                        })

            # 5. Streamtape directo
            for srv_name, dec_url in decoded_servers:
                if srv_name == 'streamtape' or 'streamtape.com' in dec_url.lower():
                    direct = extract_streamtape_mp4(dec_url, self.session)
                    if direct and direct not in seen_urls:
                        seen_urls.add(direct)
                        yield (direct, 'JKAnime (Streamtape)', {
                            'Referer': dec_url,
                            'User-Agent': HEADERS['User-Agent']
                        })

            # 6. Reproductores embebidos directos de JKAnime
            video_iframes = re.findall(r'video\[\d+\]\s*=\s*[\'"](.*?)[\'"];', r.text)
            for iframe in video_iframes:
                direct = extract_jk_desu_mp4(iframe, referer=url, session=self.session)
                if direct and direct not in seen_urls:
                    seen_urls.add(direct)
                    yield (direct, 'JKAnime (Servidor Directo)', {'Referer': url, 'User-Agent': HEADERS['User-Agent']})

            # 7. Respaldo universal con yt-dlp sobre servidores embebidos
            for srv_name, dec_url in decoded_servers:
                if any(k in srv_name for k in [
                    'streamtape', 'okru', 'voe', 'yourupload', 'mp4upload',
                    'streamwish', 'filemoon', 'vidhide', 'doodstream', 'mixdrop'
                ]):
                    yt_u = f"ytdlp://{dec_url}"
                    if dec_url.startswith('http') and yt_u not in seen_urls:
                        seen_urls.add(yt_u)
                        yield (yt_u, f"JKAnime ({srv_name.title()} via yt-dlp)", {'Referer': url})
        except Exception:
            pass

    def get_episode_candidates(self, slug, ep_num):
        return list(self.iter_episode_candidates(slug, ep_num))

    def get_episode_download(self, slug, ep_num):
        for cand in self.iter_episode_candidates(slug, ep_num):
            return cand
        return None


class TioAnimeScraper:
    BASE_URL = 'https://tioanime.com'

    def __init__(self, session=None):
        self.session = session or requests.Session()

    def search(self, query):
        """Busca animes en TioAnime."""
        url = f'{self.BASE_URL}/directorio?q={quote_plus(query)}'
        results = []
        try:
            r = self.session.get(url, headers=HEADERS, timeout=12)
            if r.status_code != 200:
                return results
            soup = BeautifulSoup(r.text, 'html.parser')
            seen_slugs = set()

            articles = soup.select('article.anime')
            for art in articles:
                a = art.find('a')
                if not a or not a.get('href'):
                    continue
                href = a.get('href', '').strip()
                slug = href.split('/anime/')[-1].strip('/')
                if not slug or slug in seen_slugs:
                    continue
                seen_slugs.add(slug)

                h3 = art.find(['h3', 'h2', 'span', 'p'])
                title = h3.text.strip() if h3 else slug.replace('-', ' ').title()

                img = art.find('img')
                img_url = (self.BASE_URL + img.get('src')) if img and img.get('src') else ''

                results.append({
                    'title': title,
                    'slug': slug,
                    'tio_slug': slug,
                    'url': f'{self.BASE_URL}/anime/{slug}',
                    'image': img_url,
                    'source': 'TioAnime'
                })
        except Exception:
            pass
        return results

    def get_by_genre(self, genre_code, limit=5):
        """Obtiene animes filtrados por género en TioAnime."""
        animes = []
        page = 1
        seen_slugs = set()

        while len(animes) < limit and page <= 12:
            url = f"{self.BASE_URL}/directorio?genero={genre_code}&p={page}"
            try:
                r = self.session.get(url, headers=HEADERS, timeout=10)
                if r.status_code != 200:
                    break
                soup = BeautifulSoup(r.text, 'html.parser')
                articles = soup.select('article.anime')
                if not articles:
                    break

                for art in articles:
                    a = art.find('a')
                    if not a:
                        continue
                    href = a.get('href', '')
                    slug = href.split('/anime/')[-1].strip('/')
                    if not slug or slug in seen_slugs:
                        continue
                    seen_slugs.add(slug)

                    h3 = art.find(['h3', 'h2', 'span', 'p'])
                    title = h3.text.strip() if h3 else slug.replace('-', ' ').title()

                    img = art.find('img')
                    img_url = (self.BASE_URL + img.get('src')) if img and img.get('src') else ''

                    animes.append({
                        'title': title,
                        'slug': slug,
                        'tio_slug': slug,
                        'url': f"{self.BASE_URL}/anime/{slug}",
                        'image': img_url,
                        'source': 'TioAnime'
                    })

                    if len(animes) >= limit:
                        break
                page += 1
            except Exception:
                break

        return animes

    def get_anime_details(self, slug):
        """Obtiene la lista ordenada de episodios disponibles en TioAnime."""
        url = f'{self.BASE_URL}/anime/{slug}'
        episodes = []
        try:
            r = self.session.get(url, headers=HEADERS, timeout=10)
            if r.status_code == 200:
                m = re.search(r'var\s+episodes\s*=\s*(\[.*?\]);', r.text)
                if m:
                    episodes = json.loads(m.group(1))
                    episodes.sort()
        except Exception:
            pass
        return episodes

    def get_franchise(self, base_slug):
        """
        Detecta temporadas, películas, OVAs y especiales enlazados en la página de TioAnime.
        """
        url = f"{self.BASE_URL}/anime/{base_slug}"
        franchise = []
        try:
            r = self.session.get(url, headers=HEADERS, timeout=10)
            if r.status_code != 200:
                return franchise

            soup = BeautifulSoup(r.text, 'html.parser')

            main_title_elem = soup.find('h1')
            main_title = main_title_elem.text.strip() if main_title_elem else base_slug.replace('-', ' ').title()
            type_span = soup.find('span', class_=re.compile(r'anime-type'))
            main_type = type_span.text.strip() if type_span else 'TV'

            main_genre = ''
            genre_a = soup.find('a', href=re.compile(r'genero='))
            if genre_a and genre_a.text.strip():
                main_genre = genre_a.text.strip()

            franchise.append({
                'title': main_title,
                'slug': base_slug,
                'tio_slug': base_slug,
                'type': main_type,
                'genre': main_genre,
                'is_main': True,
                'url': url,
                'source': 'TioAnime'
            })

            seen_slugs = {base_slug}

            for ul in soup.find_all('ul'):
                for li in ul.find_all('li'):
                    art = li.find('article', class_=lambda c: c and 'anime' in str(c))
                    if not art:
                        continue
                    a = art.find('a', href=lambda h: h and '/anime/' in h)
                    if not a:
                        continue
                    rel_slug = a['href'].split('/anime/')[-1].strip('/')
                    if rel_slug in seen_slugs:
                        continue
                    seen_slugs.add(rel_slug)

                    t_elem = art.find('h3', class_='title') or a
                    rel_title = t_elem.text.strip()

                    t_span = art.find('span', class_=re.compile(r'anime-type'))
                    rel_type = t_span.text.strip() if t_span else 'Anime'

                    franchise.append({
                        'title': rel_title,
                        'slug': rel_slug,
                        'tio_slug': rel_slug,
                        'type': rel_type,
                        'is_main': False,
                        'url': f"{self.BASE_URL}/anime/{rel_slug}",
                        'source': 'TioAnime'
                    })
        except Exception:
            pass

        return franchise

    def iter_episode_candidates(self, slug, ep_num):
        """Generador perezoso de servidores para un episodio en TioAnime."""
        url = f'{self.BASE_URL}/ver/{slug}-{ep_num}'
        seen_urls = set()

        try:
            r = self.session.get(url, headers=HEADERS, timeout=10)
            if r.status_code != 200:
                return

            # 1. Tabla de descargas directas en HTML
            soup = BeautifulSoup(r.text, 'html.parser')
            table = soup.find('table')
            if table:
                for tr in table.find_all('tr'):
                    tds = [td.text.strip() for td in tr.find_all('td')]
                    a = tr.find('a')
                    if tds and a and a.get('href'):
                        srv = tds[0].lower()
                        href = a.get('href').strip()
                        if 'mediafire' in srv or 'mediafire.com' in href:
                            direct = extract_mediafire_mp4(href, self.session)
                            if direct and direct not in seen_urls:
                                seen_urls.add(direct)
                                yield (direct, 'TioAnime (Mediafire)', HEADERS)
                        elif 'yourupload' in srv or 'yourupload.com' in href:
                            direct = extract_yourupload_mp4(href, referer=url, session=self.session)
                            if direct and direct not in seen_urls:
                                seen_urls.add(direct)
                                yield (direct, 'TioAnime (YourUpload Tabla)', {
                                    'Referer': 'https://www.yourupload.com/',
                                    'User-Agent': HEADERS['User-Agent']
                                })

            # 2. Variable videos de los reproductores
            v_match = re.search(r'var\s+videos\s*=\s*(\[.*?\]);', r.text)
            if v_match:
                videos = json.loads(v_match.group(1))
                for s_name, embed_url, _, _ in videos:
                    s_low = s_name.lower()
                    if s_low == 'yourupload' or 'yourupload' in embed_url.lower():
                        direct = extract_yourupload_mp4(embed_url, referer=url, session=self.session)
                        if direct and direct not in seen_urls:
                            seen_urls.add(direct)
                            yield (direct, 'TioAnime (YourUpload)', {
                                'Referer': 'https://www.yourupload.com/',
                                'User-Agent': HEADERS['User-Agent']
                            })
                    if s_low == 'mp4upload' or 'mp4upload' in embed_url.lower():
                        direct = extract_mp4upload_mp4(embed_url, self.session)
                        if direct and direct not in seen_urls:
                            seen_urls.add(direct)
                            yield (direct, 'TioAnime (Mp4upload)', {
                                'Referer': 'https://www.yourupload.com/',
                                'User-Agent': HEADERS['User-Agent']
                            })
                    if s_low == 'streamtape' or 'streamtape' in embed_url.lower():
                        direct = extract_streamtape_mp4(embed_url, self.session)
                        if direct and direct not in seen_urls:
                            seen_urls.add(direct)
                            yield (direct, 'TioAnime (Streamtape)', {
                                'Referer': embed_url,
                                'User-Agent': HEADERS['User-Agent']
                            })

                # Respaldo con yt-dlp sobre servidores embebidos de TioAnime
                for s_name, embed_url, _, _ in videos:
                    s_low = s_name.lower()
                    if any(k in s_low for k in [
                        'okru', 'yourupload', 'mp4upload', 'voe',
                        'streamtape', 'filemoon', 'streamwish', 'vidhide'
                    ]):
                        yt_u = f"ytdlp://{embed_url}"
                        if embed_url.startswith('http') and yt_u not in seen_urls:
                            seen_urls.add(yt_u)
                            yield (yt_u, f"TioAnime ({s_name} via yt-dlp)", {'Referer': url})
        except Exception:
            pass

    def get_episode_candidates(self, slug, ep_num):
        return list(self.iter_episode_candidates(slug, ep_num))

    def get_episode_download(self, slug, ep_num):
        for cand in self.iter_episode_candidates(slug, ep_num):
            return cand
        return None


class AnimeFLVScraper:
    """Tercera fuente de respaldo (AnimeFLV) para búsqueda, episodios y servidores."""
    BASE_URL = 'https://www3.animeflv.net'

    def __init__(self, session=None):
        self.session = session or requests.Session()

    def search(self, query):
        url = f'{self.BASE_URL}/browse?q={quote_plus(query)}'
        results = []
        try:
            r = self.session.get(url, headers=HEADERS, timeout=10)
            if r.status_code != 200:
                return results
            soup = BeautifulSoup(r.text, 'html.parser')
            seen_slugs = set()

            for art in soup.select('article.Anime'):
                a = art.find('a', href=True)
                if not a:
                    continue
                href = a['href'].strip()
                slug = href.split('/anime/')[-1].strip('/')
                if not slug or slug in seen_slugs:
                    continue
                seen_slugs.add(slug)

                h3 = art.find(['h3', 'h2'])
                title = h3.text.strip() if h3 else slug.replace('-', ' ').title()
                t_span = art.find('span', class_=re.compile(r'Type'))
                item_type = t_span.text.strip() if t_span else 'TV'

                img = art.find('img')
                img_src = img.get('src', '') if img else ''
                if img_src.startswith('/'):
                    img_src = self.BASE_URL + img_src

                results.append({
                    'title': title,
                    'slug': slug,
                    'flv_slug': slug,
                    'type': item_type,
                    'url': f'{self.BASE_URL}/anime/{slug}',
                    'image': img_src,
                    'source': 'AnimeFLV'
                })
        except Exception:
            pass
        return results

    def get_anime_details(self, slug):
        url = f'{self.BASE_URL}/anime/{slug}'
        episodes = []
        try:
            r = self.session.get(url, headers=HEADERS, timeout=10)
            if r.status_code == 200:
                m = re.search(r'var\s+episodes\s*=\s*(\[\[.*?\]\]);', r.text)
                if m:
                    raw_pairs = json.loads(m.group(1))
                    episodes = sorted({int(pair[0]) for pair in raw_pairs if pair and isinstance(pair[0], int)})
        except Exception:
            pass
        return episodes

    def get_episode_candidates(self, slug, ep_num):
        url = f'{self.BASE_URL}/ver/{slug}-{ep_num}'
        candidates = []
        seen_urls = set()

        def _add(direct_u, label, hdrs):
            if direct_u and direct_u not in seen_urls:
                seen_urls.add(direct_u)
                candidates.append((direct_u, label, hdrs))

        try:
            r = self.session.get(url, headers=HEADERS, timeout=10)
            if r.status_code != 200:
                return candidates

            soup = BeautifulSoup(r.text, 'html.parser')
            for a in soup.find_all('a', href=True):
                href = a['href'].strip()
                if 'mediafire.com' in href.lower():
                    direct = extract_mediafire_mp4(href, self.session)
                    if direct:
                        _add(direct, 'AnimeFLV (Mediafire)', HEADERS)

            m = re.search(r'var\s+videos\s*=\s*(\{.*?\});', r.text)
            if m:
                v_data = json.loads(m.group(1))
                sub_list = v_data.get('SUB', [])
                for srv in sub_list:
                    code_url = srv.get('code') or srv.get('url') or ''
                    s_title = (srv.get('title') or '').lower()
                    if 'yourupload' in s_title or 'yourupload' in code_url.lower():
                        direct = extract_yourupload_mp4(code_url, referer=url, session=self.session)
                        if direct:
                            _add(direct, 'AnimeFLV (YourUpload)', {
                                'Referer': 'https://www.yourupload.com/',
                                'User-Agent': HEADERS['User-Agent']
                            })
                    if 'streamtape' in s_title or 'stape' in s_title or 'streamtape' in code_url.lower():
                        direct = extract_streamtape_mp4(code_url, self.session)
                        if direct:
                            _add(direct, 'AnimeFLV (Streamtape)', {
                                'Referer': code_url,
                                'User-Agent': HEADERS['User-Agent']
                            })
                for srv in sub_list:
                    code_url = srv.get('code') or srv.get('url') or ''
                    s_title = srv.get('title') or 'Embed'
                    if code_url.startswith('http') and any(
                        k in s_title.lower() for k in [
                            'streamtape', 'okru', 'yourupload', 'mp4upload',
                            'voe', 'stape', 'sw', 'streamwish', 'filemoon'
                        ]
                    ):
                        _add(f"ytdlp://{code_url}", f"AnimeFLV ({s_title} via yt-dlp)", {'Referer': url})
        except Exception:
            pass
        return candidates

    def get_episode_download(self, slug, ep_num):
        cands = self.get_episode_candidates(slug, ep_num)
        return cands[0] if cands else None


class UnifiedAnimeService:
    """
    Servicio unificado impulsado por el Agente Inteligente que combina JKAnime y TioAnime
    para descubrir todas las temporadas, películas y OVAs de cada serie y encontrar enlaces
    directos de descarga para todos sus capítulos.
    """

    def __init__(self, agent=None):
        self.session = requests.Session()
        self.jk = JKAnimeScraper(self.session)
        self.tio = TioAnimeScraper(self.session)
        self.flv = AnimeFLVScraper(self.session)
        self.agent = agent or _DEFAULT_AGENT

    def abort_active_requests(self):
        """
        Cierra de inmediato las conexiones HTTP en curso y renueva la sesión
        para que cualquier cancelación del usuario sea instantánea y permita
        iniciar una nueva descarga de inmediato.
        """
        try:
            self.session.close()
        except Exception:
            pass
        self.session = requests.Session()
        self.jk.session = self.session
        self.tio.session = self.session
        self.flv.session = self.session

    def search(self, query):
        """Busca en JKAnime, TioAnime y AnimeFLV combinando y vinculando resultados de las 3 fuentes."""
        results = []
        by_norm_title = {}

        # 1. Buscar en JKAnime
        for item in self.jk.search(query):
            norm_t = self.agent._clean_string(item['title'])
            item['jk_slug'] = item['slug']
            item['sources'] = ['JKAnime']
            by_norm_title[norm_t] = item
            results.append(item)

        # 2. Buscar en TioAnime y fusionar si es el mismo anime/temporada/película
        for item in self.tio.search(query):
            norm_t = self.agent._clean_string(item['title'])
            if norm_t in by_norm_title:
                existing = by_norm_title[norm_t]
                existing['tio_slug'] = item['slug']
                if not existing.get('image') and item.get('image'):
                    existing['image'] = item['image']
                if 'TioAnime' not in existing.get('sources', []):
                    existing.setdefault('sources', []).append('TioAnime')
                existing['source'] = ' + '.join(existing['sources'])
            else:
                item['tio_slug'] = item['slug']
                item['sources'] = ['TioAnime']
                by_norm_title[norm_t] = item
                results.append(item)

        # 3. Buscar en AnimeFLV y fusionar como tercera fuente
        for item in self.flv.search(query):
            norm_t = self.agent._clean_string(item['title'])
            if norm_t in by_norm_title:
                existing = by_norm_title[norm_t]
                existing['flv_slug'] = item['slug']
                if not existing.get('image') and item.get('image'):
                    existing['image'] = item['image']
                if 'AnimeFLV' not in existing.get('sources', []):
                    existing.setdefault('sources', []).append('AnimeFLV')
                existing['source'] = ' + '.join(existing['sources'])
            else:
                item['flv_slug'] = item['slug']
                item['sources'] = ['AnimeFLV']
                by_norm_title[norm_t] = item
                results.append(item)

        return results

    def get_by_genre(
        self, genre_name_or_code, limit=5, agent=None, dest_dir=None,
        skip_existing=True, on_skip=None, should_stop=None
    ):
        """
        Obtiene animes del género combinando JKAnime y TioAnime, usando el Agente
        para evitar franquicias repetidas o animes ya descargados en la biblioteca.
        """
        if should_stop and should_stop():
            return []

        active_agent = agent or self.agent
        code = ANIME_GENRES.get(genre_name_or_code, genre_name_or_code.lower())

        # Recolectar candidatos de TioAnime y de JKAnime
        raw_candidates = []
        tio_list = self.tio.get_by_genre(code, limit=limit * 3)
        if should_stop and should_stop():
            return []
        jk_list = self.jk.get_by_genre(code, limit=limit * 3)
        if should_stop and should_stop():
            return []

        # Intercalar candidatos de ambas fuentes para máxima cobertura
        max_len = max(len(tio_list), len(jk_list))
        for i in range(max_len):
            if i < len(jk_list):
                raw_candidates.append(jk_list[i])
            if i < len(tio_list):
                raw_candidates.append(tio_list[i])

        selected_animes = []
        seen_franchises = set()

        for cand in raw_candidates:
            title = cand['title']
            canon_fran = active_agent.extract_canonical_franchise(title, dest_dir)
            norm_fran = active_agent._clean_string(canon_fran)

            if not norm_fran or norm_fran in seen_franchises:
                continue

            if skip_existing and dest_dir:
                already_exists, existing_name, ep_cnt = active_agent.is_anime_already_downloaded(title, dest_dir)
                if already_exists:
                    active_agent.record_duplicate_prevented()
                    seen_franchises.add(norm_fran)
                    if on_skip:
                        on_skip(title, existing_name, ep_cnt)
                    continue

            seen_franchises.add(norm_fran)
            selected_animes.append(cand)
            if len(selected_animes) >= limit:
                break

        return selected_animes

    def get_franchise(self, base_slug, base_title=""):
        """
        El Agente busca en JKAnime y TioAnime TODAS las temporadas (Temporada 1, 2, 3, 4...),
        películas, OVAs y especiales que pertenezcan a la franquicia del anime.
        """
        canonical_name = self.agent.extract_canonical_franchise(base_title or base_slug.replace('-', ' '))
        norm_canonical = self.agent._clean_string(canonical_name)

        collected_by_key = {}

        def _merge_candidate(cand, is_direct_relation=False):
            c_title = cand.get('title', '').strip()
            if not c_title:
                return

            # Verificar con el Agente que pertenezca a la misma franquicia
            cand_canon = self.agent.extract_canonical_franchise(c_title)
            norm_cand_canon = self.agent._clean_string(cand_canon)
            norm_title = self.agent._clean_string(c_title)
            if (
                norm_cand_canon != norm_canonical
                and norm_canonical not in norm_title
                and not norm_cand_canon.startswith(norm_canonical + " ")
                and not norm_canonical.startswith(norm_cand_canon + " ")
            ):
                return
            subfolder = self.agent.classify_subfolder(c_title, cand.get('type', ''))

            # Inferir tipo correcto si el candidato es Película, OVA o Especial
            c_type = cand.get('type', 'TV')
            if subfolder == "Películas":
                c_type = "Película"
            elif subfolder == "OVAs":
                c_type = "OVA"
            elif subfolder == "Especiales":
                c_type = "Especial"

            # Buscar si ya tenemos este elemento registrado (por título normalizado o por slug compartido)
            match_key = None
            c_slug = cand.get('slug')
            for k, existing in collected_by_key.items():
                if k == norm_title:
                    match_key = k
                    break
                if c_slug and c_slug in (existing.get('slug'), existing.get('jk_slug'), existing.get('tio_slug')):
                    match_key = k
                    break
                if cand.get('jk_slug') and existing.get('jk_slug') == cand.get('jk_slug'):
                    match_key = k
                    break
                if cand.get('tio_slug') and existing.get('tio_slug') == cand.get('tio_slug'):
                    match_key = k
                    break
                # Si ambos apuntan a la misma temporada numérica (ej. Temporada 2) y no son películas distintas
                if subfolder.startswith("Temporada ") and existing.get('subfolder') == subfolder:
                    match_key = k
                    break

            if match_key:
                entry = collected_by_key[match_key]
                if cand.get('jk_slug') and not entry.get('jk_slug'):
                    entry['jk_slug'] = cand['jk_slug']
                if cand.get('tio_slug') and not entry.get('tio_slug'):
                    entry['tio_slug'] = cand['tio_slug']
                if cand.get('genre') and not entry.get('genre'):
                    entry['genre'] = cand['genre']
                if cand.get('source') == 'JKAnime' and 'JKAnime' not in entry['sources']:
                    entry['sources'].append('JKAnime')
                if cand.get('source') == 'TioAnime' and 'TioAnime' not in entry['sources']:
                    entry['sources'].append('TioAnime')
                entry['source'] = ' + '.join(entry['sources'])
            else:
                src = cand.get('source', 'JKAnime')
                collected_by_key[norm_title] = {
                    'title': c_title,
                    'slug': cand.get('slug'),
                    'jk_slug': cand.get('jk_slug') or (cand.get('slug') if src == 'JKAnime' else None),
                    'tio_slug': cand.get('tio_slug') or (cand.get('slug') if src == 'TioAnime' else None),
                    'type': c_type,
                    'genre': cand.get('genre', ''),
                    'subfolder': subfolder,
                    'is_main': (subfolder == "Temporada 1"),
                    'sources': [src],
                    'source': src
                }

        # 1. Buscar relaciones directas en JKAnime y TioAnime
        for item in self.jk.get_franchise(base_slug):
            _merge_candidate(item, is_direct_relation=True)

        for item in self.tio.get_franchise(base_slug):
            _merge_candidate(item, is_direct_relation=True)

        # 2. Búsqueda activa del Agente por nombre de franquicia en JKAnime y TioAnime
        #    para encontrar temporadas 3, 4, películas y OVAs que no estén enlazadas directamente
        for item in self.jk.search(canonical_name):
            _merge_candidate(item, is_direct_relation=False)

        for item in self.tio.search(canonical_name):
            _merge_candidate(item, is_direct_relation=False)

        if not collected_by_key:
            sub = self.agent.classify_subfolder(base_title or base_slug)
            return [{
                'title': base_title or base_slug.replace('-', ' ').title(),
                'slug': base_slug,
                'jk_slug': base_slug,
                'tio_slug': base_slug,
                'type': 'TV',
                'subfolder': sub,
                'is_main': True,
                'sources': ['JKAnime', 'TioAnime'],
                'source': 'JKAnime + TioAnime'
            }]

        # Ordenar lógicamente: Temporada 1 -> Temporada 2 -> ... -> Películas -> OVAs -> Especiales
        def _sort_key(entry):
            sf = entry.get('subfolder', 'Temporada 1')
            m = re.search(r'Temporada\s*(\d+)', sf)
            if m:
                return (0, int(m.group(1)), entry['title'])
            if 'Temporada Final' in sf:
                return (1, 99, entry['title'])
            if sf == 'Películas':
                return (2, 0, entry['title'])
            if sf == 'OVAs':
                return (3, 0, entry['title'])
            return (4, 0, entry['title'])

        sorted_franchise = sorted(collected_by_key.values(), key=_sort_key)
        return sorted_franchise

    def _ensure_cross_site_slugs(self, anime_item):
        """
        Si un elemento de la franquicia solo tiene el slug de TioAnime o solo el de JKAnime,
        el Agente busca automáticamente su equivalente en la otra plataforma.
        """
        title = anime_item.get('title', '')
        slug = anime_item.get('slug', '')
        norm_target = self.agent._clean_string(title)

        if not anime_item.get('jk_slug'):
            # Probar búsqueda rápida en JKAnime por título
            jk_Matches = self.jk.search(title)
            for m in jk_Matches:
                if self.agent._clean_string(m['title']) == norm_target:
                    anime_item['jk_slug'] = m['slug']
                    break
            if not anime_item.get('jk_slug') and jk_Matches:
                # Verificar si misma subcarpeta y misma franquicia
                target_sub = self.agent.classify_subfolder(title, anime_item.get('type', ''))
                for m in jk_Matches:
                    if self.agent.classify_subfolder(m['title'], m.get('type', '')) == target_sub:
                        anime_item['jk_slug'] = m['slug']
                        break
            if not anime_item.get('jk_slug'):
                anime_item['jk_slug'] = slug

        if not anime_item.get('tio_slug'):
            tio_Matches = self.tio.search(title)
            for m in tio_Matches:
                if self.agent._clean_string(m['title']) == norm_target:
                    anime_item['tio_slug'] = m['slug']
                    break
            if not anime_item.get('tio_slug') and tio_Matches:
                target_sub = self.agent.classify_subfolder(title, anime_item.get('type', ''))
                for m in tio_Matches:
                    if self.agent.classify_subfolder(m['title'], m.get('type', '')) == target_sub:
                        anime_item['tio_slug'] = m['slug']
                        break
            if not anime_item.get('tio_slug'):
                anime_item['tio_slug'] = slug

    def get_episodes(self, anime_item):
        """
        Consulta JKAnime, TioAnime y AnimeFLV para obtener la lista completa de capítulos
        de la temporada, película u OVA sin que falte ninguno.
        """
        self._ensure_cross_site_slugs(anime_item)
        jk_slug = anime_item.get('jk_slug') or anime_item.get('slug')
        tio_slug = anime_item.get('tio_slug') or anime_item.get('slug')
        flv_slug = anime_item.get('flv_slug') or anime_item.get('slug')

        ep_set = set()

        # 1. Consultar TioAnime
        if tio_slug:
            tio_eps = self.tio.get_anime_details(tio_slug)
            if tio_eps:
                ep_set.update(tio_eps)

        # 2. Consultar JKAnime
        if jk_slug:
            jk_count = self.jk.get_anime_details(jk_slug)
            if jk_count > 0:
                ep_set.update(range(1, jk_count + 1))

        # 3. Consultar AnimeFLV
        if flv_slug:
            flv_eps = self.flv.get_anime_details(flv_slug)
            if flv_eps:
                ep_set.update(flv_eps)

        if ep_set:
            return sorted(ep_set)

        return [1]

    def iter_download_candidates(self, anime_item, ep_num):
        """
        Generador perezoso (lazy) que prueba en tiempo real múltiples proveedores
        (JKAnime, TioAnime, AnimeFLV) y servidores. Entrega el primer servidor funcional
        de inmediato, y solo busca los slugs de los otros sitios si hace falta hacer failover.
        """
        base_slug = anime_item.get('slug', '')
        jk_slug = anime_item.get('jk_slug') or base_slug
        tio_slug = anime_item.get('tio_slug') or base_slug

        seen_urls = set()
        yielded_any = False
        prefer_jk = (anime_item.get('source', '').startswith('JKAnime'))

        # 1. Probar de inmediato el proveedor principal sin esperar búsquedas cruzadas
        primary_fn = self.jk.iter_episode_candidates if prefer_jk else self.tio.iter_episode_candidates
        primary_slug = jk_slug if prefer_jk else tio_slug
        if primary_slug:
            for cand in primary_fn(primary_slug, ep_num):
                if cand[0] not in seen_urls:
                    seen_urls.add(cand[0])
                    yielded_any = True
                    yield cand

        # 2. Si el proveedor principal falló o se agotó, resolver slugs cruzados en otros proveedores
        self._ensure_cross_site_slugs(anime_item)
        jk_slug = anime_item.get('jk_slug') or base_slug
        tio_slug = anime_item.get('tio_slug') or base_slug
        flv_slug = anime_item.get('flv_slug') or base_slug

        secondary_fn = self.tio.iter_episode_candidates if prefer_jk else self.jk.iter_episode_candidates
        secondary_slug = tio_slug if prefer_jk else jk_slug
        if secondary_slug:
            for cand in secondary_fn(secondary_slug, ep_num):
                if cand[0] not in seen_urls:
                    seen_urls.add(cand[0])
                    yielded_any = True
                    yield cand

        # Probar tercera fuente (AnimeFLV) si los anteriores fallaron
        if not anime_item.get('flv_slug') and anime_item.get('title'):
            norm_t = self.agent._clean_string(anime_item['title'])
            for m in self.flv.search(anime_item['title']):
                if self.agent._clean_string(m['title']) == norm_t:
                    flv_slug = m['slug']
                    anime_item['flv_slug'] = flv_slug
                    break

        if flv_slug:
            for cand in self.flv.get_episode_candidates(flv_slug, ep_num):
                if cand[0] not in seen_urls:
                    seen_urls.add(cand[0])
                    yielded_any = True
                    yield cand

        # Rescate profundo buscando variaciones del título en los 3 proveedores
        if not yielded_any and anime_item.get('title'):
            title = anime_item['title']
            canon = self.agent.extract_canonical_franchise(title)
            target_sub = anime_item.get('subfolder') or self.agent.classify_subfolder(title, anime_item.get('type', ''))

            for query_var in {title, canon}:
                if not query_var:
                    continue
                for scraper in [self.jk, self.tio, self.flv]:
                    for res in scraper.search(query_var):
                        res_sub = self.agent.classify_subfolder(res['title'], res.get('type', ''))
                        if res_sub == target_sub:
                            for cand in scraper.get_episode_candidates(res['slug'], ep_num):
                                if cand[0] not in seen_urls:
                                    seen_urls.add(cand[0])
                                    yield cand

    def resolve_all_download_candidates(self, anime_item, ep_num):
        """
        El Agente IA recopila una lista priorizada de TODOS los proveedores
        (JKAnime, TioAnime, AnimeFLV) y TODOS los servidores (Mediafire, YourUpload,
        Mp4upload, Streamtape, Directo, Okru, VOE, Streamwish via yt-dlp).
        Si la primera opción falla al descargar, el Agente prueba automáticamente
        los siguientes servidores y páginas hasta asegurar la descarga.
        """
        self._ensure_cross_site_slugs(anime_item)
        jk_slug = anime_item.get('jk_slug') or anime_item.get('slug')
        tio_slug = anime_item.get('tio_slug') or anime_item.get('slug')
        flv_slug = anime_item.get('flv_slug') or anime_item.get('slug')

        # Si aún no tiene flv_slug, buscarlo por título en AnimeFLV
        if not anime_item.get('flv_slug') and anime_item.get('title'):
            norm_t = self.agent._clean_string(anime_item['title'])
            for m in self.flv.search(anime_item['title']):
                if self.agent._clean_string(m['title']) == norm_t:
                    flv_slug = m['slug']
                    anime_item['flv_slug'] = flv_slug
                    break

        all_candidates = []
        seen_urls = set()

        def _extend(cand_list):
            for u, lbl, hdr in cand_list:
                if u not in seen_urls:
                    seen_urls.add(u)
                    all_candidates.append((u, lbl, hdr))

        prefer_jk = (anime_item.get('source', '').startswith('JKAnime'))
        if prefer_jk:
            if jk_slug:
                _extend(self.jk.get_episode_candidates(jk_slug, ep_num))
            if tio_slug:
                _extend(self.tio.get_episode_candidates(tio_slug, ep_num))
        else:
            if tio_slug:
                _extend(self.tio.get_episode_candidates(tio_slug, ep_num))
            if jk_slug:
                _extend(self.jk.get_episode_candidates(jk_slug, ep_num))

        if flv_slug:
            _extend(self.flv.get_episode_candidates(flv_slug, ep_num))

        # Si no se encontró en ningún proveedor con los slugs iniciales, hacer rescate profundo
        # buscando por el título canónico y alias en las 3 páginas
        if not all_candidates and anime_item.get('title'):
            title = anime_item['title']
            canon = self.agent.extract_canonical_franchise(title)
            target_sub = anime_item.get('subfolder') or self.agent.classify_subfolder(title, anime_item.get('type', ''))

            for query_var in {title, canon}:
                if not query_var:
                    continue
                for provider_name, scraper in [('JKAnime', self.jk), ('TioAnime', self.tio), ('AnimeFLV', self.flv)]:
                    for res in scraper.search(query_var):
                        res_sub = self.agent.classify_subfolder(res['title'], res.get('type', ''))
                        if res_sub == target_sub:
                            _extend(scraper.get_episode_candidates(res['slug'], ep_num))
                            if all_candidates:
                                break

        # Ordenar priorizando enlaces HTTP directos (.mp4) antes que los respaldos yt-dlp
        direct_http = [c for c in all_candidates if not c[0].startswith("ytdlp://")]
        ytdlp_fallbacks = [c for c in all_candidates if c[0].startswith("ytdlp://")]
        return direct_http + ytdlp_fallbacks

    def resolve_download_url(self, anime_item, ep_num):
        """Devuelve el primer candidato disponible (compatibilidad directa)."""
        cands = self.resolve_all_download_candidates(anime_item, ep_num)
        return cands[0] if cands else None
