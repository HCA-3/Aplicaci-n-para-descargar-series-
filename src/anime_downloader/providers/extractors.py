"""
Extractores directos de enlaces MP4 para servidores de video externos
(Mediafire, YourUpload, Mp4upload, Streamtape y reproductor directo de JKAnime).
"""

import re
import requests
from bs4 import BeautifulSoup

from anime_downloader.config import HEADERS


def extract_mediafire_mp4(mf_url, session=None):
    """Extrae el enlace directo de descarga .mp4 desde una página de Mediafire."""
    s = session or requests.Session()
    try:
        r = s.get(mf_url.strip(), headers=HEADERS, timeout=10)
        if r.status_code != 200:
            return None
        soup = BeautifulSoup(r.text, "html.parser")
        btn = soup.find("a", id="downloadButton")
        if btn and btn.get("href"):
            direct = btn.get("href").strip()
            if direct.startswith("http"):
                return direct
        m = re.search(r'https?://download[^\s"\'<>]+', r.text)
        if m:
            return m.group(0)
    except Exception:
        pass
    return None


def extract_yourupload_mp4(yu_url, referer="https://tioanime.com/", session=None):
    """Extrae el enlace directo de video .mp4 desde YourUpload."""
    s = session or requests.Session()
    req_headers = dict(HEADERS)
    req_headers["Referer"] = referer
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
        m = re.search(
            r"document\.getElementById\(['\"]ideoooolink['\"]\)\.innerHTML\s*=\s*['\"]([^'\"]+)['\"]\s*\+\s*\(['\"]([^'\"]+)['\"]\)\.substring\((\d+)\)",
            r.text,
        )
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


def extract_jk_desu_mp4(iframe_html_or_url, referer="https://jkanime.net/", session=None):
    """Extrae el stream/video directo desde el reproductor interno de JKAnime (um.php / desu / nozomi)."""
    s = session or requests.Session()
    m_src = re.search(r'src=[\'"](https?://jkanime\.net/[^\'"]+)[\'"]', iframe_html_or_url)
    target_url = m_src.group(1) if m_src else iframe_html_or_url
    if not target_url.startswith("http"):
        return None
    req_headers = dict(HEADERS)
    req_headers["Referer"] = referer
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
