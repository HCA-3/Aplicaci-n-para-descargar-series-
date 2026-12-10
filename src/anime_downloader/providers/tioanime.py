"""
Adaptador de proveedor para TioAnime (https://tioanime.com).
Soporta búsqueda, directorio por género, detalles de episodios, franquicias
y generación perezosa (lazy) de enlaces candidatos de servidores.
"""

import json
import re
from urllib.parse import quote_plus

import requests
from bs4 import BeautifulSoup

from anime_downloader.config import HEADERS
from anime_downloader.providers.extractors import (
    extract_mediafire_mp4,
    extract_mp4upload_mp4,
    extract_streamtape_mp4,
    extract_yourupload_mp4,
)


class TioAnimeScraper:
    BASE_URL = "https://tioanime.com"

    def __init__(self, session=None):
        self.session = session or requests.Session()

    def search(self, query):
        """Busca animes en TioAnime."""
        url = f"{self.BASE_URL}/directorio?q={quote_plus(query)}"
        results = []
        try:
            r = self.session.get(url, headers=HEADERS, timeout=12)
            if r.status_code != 200:
                return results
            soup = BeautifulSoup(r.text, "html.parser")
            seen_slugs = set()

            articles = soup.select("article.anime")
            for art in articles:
                a = art.find("a")
                if not a or not a.get("href"):
                    continue
                href = a.get("href", "").strip()
                slug = href.split("/anime/")[-1].strip("/")
                if not slug or slug in seen_slugs:
                    continue
                seen_slugs.add(slug)

                h3 = art.find(["h3", "h2", "span", "p"])
                title = h3.text.strip() if h3 else slug.replace("-", " ").title()

                img = art.find("img")
                img_url = (self.BASE_URL + img.get("src")) if img and img.get("src") else ""

                results.append(
                    {
                        "title": title,
                        "slug": slug,
                        "tio_slug": slug,
                        "url": f"{self.BASE_URL}/anime/{slug}",
                        "image": img_url,
                        "source": "TioAnime",
                    }
                )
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
                soup = BeautifulSoup(r.text, "html.parser")
                articles = soup.select("article.anime")
                if not articles:
                    break

                for art in articles:
                    a = art.find("a")
                    if not a:
                        continue
                    href = a.get("href", "")
                    slug = href.split("/anime/")[-1].strip("/")
                    if not slug or slug in seen_slugs:
                        continue
                    seen_slugs.add(slug)

                    h3 = art.find(["h3", "h2", "span", "p"])
                    title = h3.text.strip() if h3 else slug.replace("-", " ").title()

                    img = art.find("img")
                    img_url = (self.BASE_URL + img.get("src")) if img and img.get("src") else ""

                    animes.append(
                        {
                            "title": title,
                            "slug": slug,
                            "tio_slug": slug,
                            "url": f"{self.BASE_URL}/anime/{slug}",
                            "image": img_url,
                            "source": "TioAnime",
                        }
                    )

                    if len(animes) >= limit:
                        break
                page += 1
            except Exception:
                break

        return animes

    def get_anime_details(self, slug):
        """Obtiene la lista ordenada de episodios disponibles en TioAnime."""
        url = f"{self.BASE_URL}/anime/{slug}"
        episodes = []
        try:
            r = self.session.get(url, headers=HEADERS, timeout=10)
            if r.status_code == 200:
                m = re.search(r"var\s+episodes\s*=\s*(\[.*?\]);", r.text)
                if m:
                    episodes = json.loads(m.group(1))
                    episodes.sort()
        except Exception:
            pass
        return episodes

    def get_franchise(self, base_slug):
        """Detecta temporadas, películas, OVAs y especiales enlazados en la página de TioAnime."""
        url = f"{self.BASE_URL}/anime/{base_slug}"
        franchise = []
        try:
            r = self.session.get(url, headers=HEADERS, timeout=10)
            if r.status_code != 200:
                return franchise

            soup = BeautifulSoup(r.text, "html.parser")

            main_title_elem = soup.find("h1")
            main_title = main_title_elem.text.strip() if main_title_elem else base_slug.replace("-", " ").title()
            type_span = soup.find("span", class_=re.compile(r"anime-type"))
            main_type = type_span.text.strip() if type_span else "TV"

            main_genre = ""
            genre_a = soup.find("a", href=re.compile(r"genero="))
            if genre_a and genre_a.text.strip():
                main_genre = genre_a.text.strip()

            franchise.append(
                {
                    "title": main_title,
                    "slug": base_slug,
                    "tio_slug": base_slug,
                    "type": main_type,
                    "genre": main_genre,
                    "is_main": True,
                    "url": url,
                    "source": "TioAnime",
                }
            )

            seen_slugs = {base_slug}

            for ul in soup.find_all("ul"):
                for li in ul.find_all("li"):
                    art = li.find("article", class_=lambda c: c and "anime" in str(c))
                    if not art:
                        continue
                    a = art.find("a", href=lambda h: h and "/anime/" in h)
                    if not a:
                        continue
                    rel_slug = a["href"].split("/anime/")[-1].strip("/")
                    if rel_slug in seen_slugs:
                        continue
                    seen_slugs.add(rel_slug)

                    t_elem = art.find("h3", class_="title") or a
                    rel_title = t_elem.text.strip()

                    t_span = art.find("span", class_=re.compile(r"anime-type"))
                    rel_type = t_span.text.strip() if t_span else "Anime"

                    franchise.append(
                        {
                            "title": rel_title,
                            "slug": rel_slug,
                            "tio_slug": rel_slug,
                            "type": rel_type,
                            "is_main": False,
                            "url": f"{self.BASE_URL}/anime/{rel_slug}",
                            "source": "TioAnime",
                        }
                    )
        except Exception:
            pass

        return franchise

    def iter_episode_candidates(self, slug, ep_num):
        """Generador perezoso de servidores para un episodio en TioAnime."""
        url = f"{self.BASE_URL}/ver/{slug}-{ep_num}"
        seen_urls = set()

        try:
            r = self.session.get(url, headers=HEADERS, timeout=10)
            if r.status_code != 200:
                return

            # 1. Tabla de descargas directas en HTML
            soup = BeautifulSoup(r.text, "html.parser")
            table = soup.find("table")
            if table:
                for tr in table.find_all("tr"):
                    tds = [td.text.strip() for td in tr.find_all("td")]
                    a = tr.find("a")
                    if tds and a and a.get("href"):
                        srv = tds[0].lower()
                        href = a.get("href").strip()
                        if "mediafire" in srv or "mediafire.com" in href:
                            direct = extract_mediafire_mp4(href, self.session)
                            if direct and direct not in seen_urls:
                                seen_urls.add(direct)
                                yield (direct, "TioAnime (Mediafire)", HEADERS)
                        elif "yourupload" in srv or "yourupload.com" in href:
                            direct = extract_yourupload_mp4(href, referer=url, session=self.session)
                            if direct and direct not in seen_urls:
                                seen_urls.add(direct)
                                yield (
                                    direct,
                                    "TioAnime (YourUpload Tabla)",
                                    {
                                        "Referer": "https://www.yourupload.com/",
                                        "User-Agent": HEADERS["User-Agent"],
                                    },
                                )

            # 2. Variable videos de los reproductores
            v_match = re.search(r"var\s+videos\s*=\s*(\[.*?\]);", r.text)
            if v_match:
                videos = json.loads(v_match.group(1))
                for s_name, embed_url, _, _ in videos:
                    s_low = s_name.lower()
                    if s_low == "yourupload" or "yourupload" in embed_url.lower():
                        direct = extract_yourupload_mp4(embed_url, referer=url, session=self.session)
                        if direct and direct not in seen_urls:
                            seen_urls.add(direct)
                            yield (
                                direct,
                                "TioAnime (YourUpload)",
                                {
                                    "Referer": "https://www.yourupload.com/",
                                    "User-Agent": HEADERS["User-Agent"],
                                },
                            )
                    if s_low == "mp4upload" or "mp4upload" in embed_url.lower():
                        direct = extract_mp4upload_mp4(embed_url, self.session)
                        if direct and direct not in seen_urls:
                            seen_urls.add(direct)
                            yield (
                                direct,
                                "TioAnime (Mp4upload)",
                                {
                                    "Referer": "https://www.mp4upload.com/",
                                    "User-Agent": HEADERS["User-Agent"],
                                },
                            )
                    if s_low == "streamtape" or "streamtape" in embed_url.lower():
                        direct = extract_streamtape_mp4(embed_url, self.session)
                        if direct and direct not in seen_urls:
                            seen_urls.add(direct)
                            yield (
                                direct,
                                "TioAnime (Streamtape)",
                                {
                                    "Referer": embed_url,
                                    "User-Agent": HEADERS["User-Agent"],
                                },
                            )

                # Respaldo con yt-dlp sobre servidores embebidos de TioAnime
                for s_name, embed_url, _, _ in videos:
                    s_low = s_name.lower()
                    if any(
                        k in s_low
                        for k in [
                            "okru",
                            "yourupload",
                            "mp4upload",
                            "voe",
                            "streamtape",
                            "filemoon",
                            "streamwish",
                            "vidhide",
                        ]
                    ):
                        yt_u = f"ytdlp://{embed_url}"
                        if embed_url.startswith("http") and yt_u not in seen_urls:
                            seen_urls.add(yt_u)
                            yield (yt_u, f"TioAnime ({s_name} via yt-dlp)", {"Referer": url})
        except Exception:
            pass

    def get_episode_candidates(self, slug, ep_num):
        return list(self.iter_episode_candidates(slug, ep_num))

    def get_episode_download(self, slug, ep_num):
        for cand in self.iter_episode_candidates(slug, ep_num):
            return cand
        return None
