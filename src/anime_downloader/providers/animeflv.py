"""
Adaptador de proveedor para AnimeFLV (https://www3.animeflv.net).
Funciona como tercera fuente de búsqueda, conteo de episodios y respaldo de servidores.
"""

import json
import re
from urllib.parse import quote_plus

import requests
from bs4 import BeautifulSoup

from anime_downloader.config import HEADERS
from anime_downloader.providers.extractors import (
    extract_mediafire_mp4,
    extract_streamtape_mp4,
    extract_yourupload_mp4,
)


class AnimeFLVScraper:
    """Tercera fuente de respaldo (AnimeFLV) para búsqueda, episodios y servidores."""

    BASE_URL = "https://www3.animeflv.net"

    def __init__(self, session=None):
        self.session = session or requests.Session()

    def search(self, query):
        url = f"{self.BASE_URL}/browse?q={quote_plus(query)}"
        results = []
        try:
            r = self.session.get(url, headers=HEADERS, timeout=10)
            if r.status_code != 200:
                return results
            soup = BeautifulSoup(r.text, "html.parser")
            seen_slugs = set()

            for art in soup.select("article.Anime"):
                a = art.find("a", href=True)
                if not a:
                    continue
                href = a["href"].strip()
                slug = href.split("/anime/")[-1].strip("/")
                if not slug or slug in seen_slugs:
                    continue
                seen_slugs.add(slug)

                h3 = art.find(["h3", "h2"])
                title = h3.text.strip() if h3 else slug.replace("-", " ").title()
                t_span = art.find("span", class_=re.compile(r"Type"))
                item_type = t_span.text.strip() if t_span else "TV"

                img = art.find("img")
                img_src = img.get("src", "") if img else ""
                if img_src.startswith("/"):
                    img_src = self.BASE_URL + img_src

                results.append(
                    {
                        "title": title,
                        "slug": slug,
                        "flv_slug": slug,
                        "type": item_type,
                        "url": f"{self.BASE_URL}/anime/{slug}",
                        "image": img_src,
                        "source": "AnimeFLV",
                    }
                )
        except Exception:
            pass
        return results

    def get_anime_details(self, slug):
        url = f"{self.BASE_URL}/anime/{slug}"
        episodes = []
        try:
            r = self.session.get(url, headers=HEADERS, timeout=10)
            if r.status_code == 200:
                m = re.search(r"var\s+episodes\s*=\s*(\[\[.*?\]\]);", r.text)
                if m:
                    raw_pairs = json.loads(m.group(1))
                    episodes = sorted({int(pair[0]) for pair in raw_pairs if pair and isinstance(pair[0], int)})
        except Exception:
            pass
        return episodes

    def get_episode_candidates(self, slug, ep_num):
        url = f"{self.BASE_URL}/ver/{slug}-{ep_num}"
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

            soup = BeautifulSoup(r.text, "html.parser")
            for a in soup.find_all("a", href=True):
                href = a["href"].strip()
                if "mediafire.com" in href.lower():
                    direct = extract_mediafire_mp4(href, self.session)
                    if direct:
                        _add(direct, "AnimeFLV (Mediafire)", HEADERS)

            m = re.search(r"var\s+videos\s*=\s*(\{.*?\});", r.text)
            if m:
                v_data = json.loads(m.group(1))
                sub_list = v_data.get("SUB", [])
                for srv in sub_list:
                    code_url = srv.get("code") or srv.get("url") or ""
                    s_title = (srv.get("title") or "").lower()
                    if "yourupload" in s_title or "yourupload" in code_url.lower():
                        direct = extract_yourupload_mp4(code_url, referer=url, session=self.session)
                        if direct:
                            _add(
                                direct,
                                "AnimeFLV (YourUpload)",
                                {
                                    "Referer": "https://www.yourupload.com/",
                                    "User-Agent": HEADERS["User-Agent"],
                                },
                            )
                    if "streamtape" in s_title or "stape" in s_title or "streamtape" in code_url.lower():
                        direct = extract_streamtape_mp4(code_url, self.session)
                        if direct:
                            _add(
                                direct,
                                "AnimeFLV (Streamtape)",
                                {
                                    "Referer": code_url,
                                    "User-Agent": HEADERS["User-Agent"],
                                },
                            )
                for srv in sub_list:
                    code_url = srv.get("code") or srv.get("url") or ""
                    s_title = srv.get("title") or "Embed"
                    if code_url.startswith("http") and any(
                        k in s_title.lower()
                        for k in [
                            "streamtape",
                            "okru",
                            "yourupload",
                            "mp4upload",
                            "voe",
                            "stape",
                            "sw",
                            "streamwish",
                            "filemoon",
                        ]
                    ):
                        _add(f"ytdlp://{code_url}", f"AnimeFLV ({s_title} via yt-dlp)", {"Referer": url})
        except Exception:
            pass
        return candidates

    def get_episode_download(self, slug, ep_num):
        cands = self.get_episode_candidates(slug, ep_num)
        return cands[0] if cands else None
