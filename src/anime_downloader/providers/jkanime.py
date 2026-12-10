"""
Adaptador de proveedor para JKAnime (https://jkanime.net).
Soporta búsqueda, directorio por género, detalles de episodios, franquicias
y generación perezosa (lazy) de enlaces candidatos de servidores.
"""

import base64
import json
import re
from urllib.parse import quote_plus

import requests
from bs4 import BeautifulSoup

from anime_downloader.config import HEADERS
from anime_downloader.providers.extractors import (
    extract_jk_desu_mp4,
    extract_mediafire_mp4,
    extract_mp4upload_mp4,
    extract_streamtape_mp4,
    extract_yourupload_mp4,
)


class JKAnimeScraper:
    BASE_URL = "https://jkanime.net"

    def __init__(self, session=None):
        self.session = session or requests.Session()

    @staticmethod
    def _normalize_jk_type(raw_type, title=""):
        rt = (raw_type or "").lower()
        tl = (title or "").lower()
        if "pelicula" in rt or "película" in rt or "movie" in rt or "movie" in tl or "película" in tl:
            return "Película"
        if "ova" in rt or "oad" in rt or "ona" in rt or " ova" in tl:
            return "OVA"
        if "especial" in rt or "special" in rt or "specials" in tl:
            return "Especial"
        return "TV"

    def search(self, query):
        """Busca animes en JKAnime por nombre o palabras clave (incluyendo temporadas, películas y OVAs)."""
        url = f"{self.BASE_URL}/buscar?q={quote_plus(query)}"
        results = []
        try:
            r = self.session.get(url, headers=HEADERS, timeout=12)
            if r.status_code != 200:
                return results
            soup = BeautifulSoup(r.text, "html.parser")
            seen_slugs = set()

            items = soup.select(".anime__item, .card")
            for item in items:
                a = item.find("a", href=True)
                if not a:
                    continue
                href = a.get("href", "").strip()
                if self.BASE_URL not in href:
                    continue
                slug = href.strip("/").split("/")[-1]
                if not slug or slug in seen_slugs or slug in ["buscar", "directorio", "genero", "horario"]:
                    continue
                seen_slugs.add(slug)

                h5 = item.find(["h5", "h3", "h4"])
                title = h5.text.strip() if h5 else a.get("title", slug.replace("-", " ").title())

                badge = item.find("span", class_=re.compile(r"badge"))
                raw_type = badge.text.strip() if badge else ""
                item_type = self._normalize_jk_type(raw_type, title)

                img = item.find("img")
                img_url = img.get("src", "") if img else ""

                results.append(
                    {
                        "title": title,
                        "slug": slug,
                        "jk_slug": slug,
                        "type": item_type,
                        "url": f"{self.BASE_URL}/{slug}/",
                        "image": img_url,
                        "source": "JKAnime",
                    }
                )
        except Exception:
            pass
        return results

    def get_by_genre(self, genre_code, limit=5):
        """Obtiene animes filtrados por género directamente desde JKAnime."""
        animes = []
        seen_slugs = set()
        jk_genre = "magia" if genre_code == "magia" else genre_code

        for page in range(1, 8):
            url = f"{self.BASE_URL}/genero/{jk_genre}/{page}/" if page > 1 else f"{self.BASE_URL}/genero/{jk_genre}/"
            try:
                r = self.session.get(url, headers=HEADERS, timeout=10)
                if r.status_code != 200:
                    break
                soup = BeautifulSoup(r.text, "html.parser")
                cards = soup.select(".card, .anime__item")
                if not cards:
                    break

                added_in_page = 0
                for card in cards:
                    a = card.find("a", href=True)
                    if not a:
                        continue
                    href = a.get("href", "").strip()
                    if self.BASE_URL not in href:
                        continue
                    slug = href.strip("/").split("/")[-1]
                    if not slug or slug in seen_slugs or slug in ["genero", "directorio", "buscar"]:
                        continue
                    seen_slugs.add(slug)

                    h5 = card.find(["h5", "h3", "h4"])
                    title = h5.text.strip() if h5 else slug.replace("-", " ").title()

                    badge = card.find("span", class_=re.compile(r"badge"))
                    raw_type = badge.text.strip() if badge else "Serie"
                    item_type = self._normalize_jk_type(raw_type, title)

                    img = card.find("img")
                    img_url = img.get("src", "") if img else ""

                    animes.append(
                        {
                            "title": title,
                            "slug": slug,
                            "jk_slug": slug,
                            "type": item_type,
                            "url": f"{self.BASE_URL}/{slug}/",
                            "image": img_url,
                            "source": "JKAnime",
                        }
                    )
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
        url = f"{self.BASE_URL}/{slug}/"
        total_episodes = 0
        try:
            r = self.session.get(url, headers=HEADERS, timeout=10)
            if r.status_code == 200:
                m = re.search(r"Episodios:?\s*</span>\s*(\d+)", r.text, re.IGNORECASE)
                if not m:
                    m = re.search(r"Episodios:\s*(\d+)", r.text, re.IGNORECASE)
                if m:
                    total_episodes = int(m.group(1))

                ep_links = re.findall(rf"/{re.escape(slug)}/(\d+)/", r.text)
                if ep_links:
                    max_link_ep = max(int(x) for x in ep_links)
                    if max_link_ep > total_episodes:
                        total_episodes = max_link_ep

                range_matches = re.findall(r"(\d+)\s*-\s*(\d+)\s*</a>", r.text)
                for _, end_ep in range_matches:
                    end_val = int(end_ep)
                    if 1 <= end_val <= 3000 and end_val > total_episodes:
                        total_episodes = end_val
        except Exception:
            pass
        return total_episodes

    def get_franchise(self, base_slug):
        """Extrae temporadas, películas, OVAs y especiales enlazados desde la página de JKAnime."""
        url = f"{self.BASE_URL}/{base_slug}/"
        franchise = []
        try:
            r = self.session.get(url, headers=HEADERS, timeout=10)
            if r.status_code != 200:
                return franchise

            soup = BeautifulSoup(r.text, "html.parser")

            h_title = (
                soup.select_one(".anime_info h3")
                or soup.select_one(".anime__details__title h3")
                or soup.find("h1")
            )
            if h_title:
                main_title = h_title.text.strip()
            else:
                title_tag = soup.find("title")
                main_title = (
                    title_tag.text.split("—")[0].split("-")[0].strip()
                    if title_tag
                    else base_slug.replace("-", " ").title()
                )

            main_type = "TV"
            main_genre = ""
            for li in soup.find_all("li"):
                txt_low = li.text.lower()
                if "tipo:" in txt_low:
                    main_type = self._normalize_jk_type(li.text, main_title)
                elif "genero" in txt_low or "género" in txt_low:
                    g_links = [a.text.strip() for a in li.find_all("a") if a.text.strip()]
                    if g_links:
                        main_genre = g_links[0]

            franchise.append(
                {
                    "title": main_title,
                    "slug": base_slug,
                    "jk_slug": base_slug,
                    "type": main_type,
                    "genre": main_genre,
                    "is_main": True,
                    "url": url,
                    "source": "JKAnime",
                }
            )
            seen_slugs = {base_slug}

            for a in soup.find_all("a", href=True):
                href = a["href"].strip()
                if not href.startswith(self.BASE_URL):
                    continue
                path_parts = [p for p in href.replace(self.BASE_URL, "").strip("/").split("/") if p]
                if len(path_parts) != 1:
                    continue
                rel_slug = path_parts[0]
                if rel_slug in seen_slugs or rel_slug in [
                    "directorio",
                    "horario",
                    "buscar",
                    "guardado",
                    "historial",
                    "notificaciones",
                ]:
                    continue

                raw_text = a.text.strip()
                if not raw_text or len(raw_text) < 2:
                    continue

                if any(
                    k in raw_text.lower()
                    for k in ["(serie)", "(pelicula)", "(película)", "(ova)", "(especial)", "(ona)"]
                ):
                    seen_slugs.add(rel_slug)
                    clean_t = re.sub(
                        r"\s*\((?:serie|pelicula|película|ova|especial|ona)\)\s*$",
                        "",
                        raw_text,
                        flags=re.I,
                    ).strip()
                    rel_type = self._normalize_jk_type(raw_text, clean_t)
                    franchise.append(
                        {
                            "title": clean_t or rel_slug.replace("-", " ").title(),
                            "slug": rel_slug,
                            "jk_slug": rel_slug,
                            "type": rel_type,
                            "is_main": False,
                            "url": f"{self.BASE_URL}/{rel_slug}/",
                            "source": "JKAnime",
                        }
                    )
        except Exception:
            pass
        return franchise

    def iter_episode_candidates(self, slug, ep_num):
        """
        Generador perezoso (lazy) que entrega los enlaces candidatos de JKAnime
        al instante y solo consulta respaldos si el servidor anterior falló.
        """
        url = f"{self.BASE_URL}/{slug}/{ep_num}/"
        seen_urls = set()

        try:
            r = self.session.get(url, headers=HEADERS, timeout=10)
            if r.status_code != 200:
                return

            m = re.search(r"var\s+servers\s*=\s*(\[.*?\]);", r.text)
            servers = json.loads(m.group(1)) if m else []

            decoded_servers = []
            for s in servers:
                srv_name = s.get("server", "").lower()
                remote = s.get("remote", "")
                try:
                    dec = base64.b64decode(remote).decode("utf-8", errors="ignore").strip()
                except Exception:
                    dec = remote.strip()
                if dec:
                    decoded_servers.append((srv_name, dec))

            # 1. Mediafire
            for srv_name, dec_url in decoded_servers:
                if srv_name == "mediafire" or "mediafire.com" in dec_url.lower():
                    direct = extract_mediafire_mp4(dec_url, self.session)
                    if direct and direct not in seen_urls:
                        seen_urls.add(direct)
                        yield (direct, "JKAnime (Mediafire)", HEADERS)

            # 2. Enlaces directos en tabla HTML
            soup = BeautifulSoup(r.text, "html.parser")
            for a in soup.find_all("a", href=True):
                href = a["href"].strip()
                if "mediafire.com" in href.lower():
                    direct = extract_mediafire_mp4(href, self.session)
                    if direct and direct not in seen_urls:
                        seen_urls.add(direct)
                        yield (direct, "JKAnime (Mediafire HTML)", HEADERS)

            # 3. YourUpload directo
            for srv_name, dec_url in decoded_servers:
                if srv_name == "yourupload" or "yourupload.com" in dec_url.lower():
                    direct = extract_yourupload_mp4(dec_url, referer=url, session=self.session)
                    if direct and direct not in seen_urls:
                        seen_urls.add(direct)
                        yield (
                            direct,
                            "JKAnime (YourUpload)",
                            {
                                "Referer": "https://www.yourupload.com/",
                                "User-Agent": HEADERS["User-Agent"],
                            },
                        )

            # 4. Mp4upload directo
            for srv_name, dec_url in decoded_servers:
                if srv_name == "mp4upload" or "mp4upload.com" in dec_url.lower():
                    direct = extract_mp4upload_mp4(dec_url, self.session)
                    if direct and direct not in seen_urls:
                        seen_urls.add(direct)
                        yield (
                            direct,
                            "JKAnime (Mp4upload)",
                            {
                                "Referer": "https://www.mp4upload.com/",
                                "User-Agent": HEADERS["User-Agent"],
                            },
                        )

            # 5. Streamtape directo
            for srv_name, dec_url in decoded_servers:
                if srv_name == "streamtape" or "streamtape.com" in dec_url.lower():
                    direct = extract_streamtape_mp4(dec_url, self.session)
                    if direct and direct not in seen_urls:
                        seen_urls.add(direct)
                        yield (
                            direct,
                            "JKAnime (Streamtape)",
                            {
                                "Referer": dec_url,
                                "User-Agent": HEADERS["User-Agent"],
                            },
                        )

            # 6. Reproductores embebidos directos de JKAnime
            video_iframes = re.findall(r'video\[\d+\]\s*=\s*[\'"](.*?)[\'"];', r.text)
            for iframe in video_iframes:
                direct = extract_jk_desu_mp4(iframe, referer=url, session=self.session)
                if direct and direct not in seen_urls:
                    seen_urls.add(direct)
                    yield (
                        direct,
                        "JKAnime (Servidor Directo)",
                        {"Referer": url, "User-Agent": HEADERS["User-Agent"]},
                    )

            # 7. Respaldo universal con yt-dlp sobre servidores embebidos
            for srv_name, dec_url in decoded_servers:
                if any(
                    k in srv_name
                    for k in [
                        "streamtape",
                        "okru",
                        "voe",
                        "yourupload",
                        "mp4upload",
                        "streamwish",
                        "filemoon",
                        "vidhide",
                        "doodstream",
                        "mixdrop",
                    ]
                ):
                    yt_u = f"ytdlp://{dec_url}"
                    if dec_url.startswith("http") and yt_u not in seen_urls:
                        seen_urls.add(yt_u)
                        yield (yt_u, f"JKAnime ({srv_name.title()} via yt-dlp)", {"Referer": url})
        except Exception:
            pass

    def get_episode_candidates(self, slug, ep_num):
        return list(self.iter_episode_candidates(slug, ep_num))

    def get_episode_download(self, slug, ep_num):
        for cand in self.iter_episode_candidates(slug, ep_num):
            return cand
        return None
