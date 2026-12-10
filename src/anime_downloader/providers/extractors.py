"""
Extractores seguros de enlaces MP4 para servidores de video externos
(Mediafire, YourUpload, Mp4upload, Streamtape y reproductor directo de JKAnime).
Todas las peticiones salientes pasan por `safe_http_get` (anti-SSRF + TLS estricto).
"""

import re
from bs4 import BeautifulSoup

from anime_downloader.config import HEADERS
from anime_downloader.core.security import SecurityError, safe_http_get, validate_download_url


def _safe_extract_url(candidate_url):
    """Valida que el enlace extraído sea HTTP/HTTPS público antes de devolverlo."""
    if not candidate_url:
        return None
    try:
        return validate_download_url(candidate_url.strip(), resolve_dns=False)
    except SecurityError:
        return None


def extract_mediafire_mp4(mf_url, session=None):
    """Extrae el enlace directo de descarga .mp4 desde una página de Mediafire."""
    try:
        r = safe_http_get(mf_url.strip(), headers=HEADERS, stream=False, timeout=10, session=session)
        if r.status_code != 200:
            return None
        soup = BeautifulSoup(r.text, "html.parser")
        btn = soup.find("a", id="downloadButton")
        if btn and btn.get("href"):
            direct = _safe_extract_url(btn.get("href"))
            if direct:
                return direct
        m = re.search(r'https?://download[^\s"\'<>]+', r.text)
        if m:
            return _safe_extract_url(m.group(0))
    except Exception:
        pass
    return None


def extract_yourupload_mp4(yu_url, referer="https://tioanime.com/", session=None):
    """Extrae el enlace directo de video .mp4 desde YourUpload."""
    req_headers = dict(HEADERS)
    req_headers["Referer"] = referer
    try:
        r = safe_http_get(yu_url.strip(), headers=req_headers, stream=False, timeout=10, session=session)
        if r.status_code != 200:
            return None
        m = re.search(r'file:\s*[\'"]([^\'"]+\.mp4[^\'"]*)[\'"]', r.text)
        if m:
            return _safe_extract_url(m.group(1))
        m2 = re.search(r'property=[\'"]og:video[\'"]\s+content=[\'"]([^\'"]+)[\'"]', r.text)
        if m2:
            return _safe_extract_url(m2.group(1))
        m3 = re.search(r'<source\s+src=[\'"]([^\'"]+\.mp4[^\'"]*)[\'"]', r.text)
        if m3:
            return _safe_extract_url(m3.group(1))
    except Exception:
        pass
    return None


def extract_mp4upload_mp4(embed_url, session=None):
    """Extrae el enlace directo .mp4 desde Mp4upload si está disponible."""
    try:
        r = safe_http_get(embed_url.strip(), headers=HEADERS, stream=False, timeout=10, session=session)
        if r.status_code != 200:
            return None
        m = re.search(r'src:\s*[\'"](https?://[^\'"]+\.mp4[^\'"]*)[\'"]', r.text)
        if m:
            return _safe_extract_url(m.group(1))
        m2 = re.search(r'https?://[^\s"\'<>]+mp4upload\.com[^\s"\'<>]+\.mp4', r.text)
        if m2:
            return _safe_extract_url(m2.group(0))
    except Exception:
        pass
    return None


def extract_streamtape_mp4(st_url, session=None):
    """Extrae el enlace directo de descarga desde Streamtape."""
    try:
        r = safe_http_get(st_url.strip(), headers=HEADERS, stream=False, timeout=10, session=session)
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
                return _safe_extract_url("https:" + raw_link + "&stream=1")
            if raw_link.startswith("/"):
                return _safe_extract_url("https://streamtape.com" + raw_link + "&stream=1")
        m2 = re.search(r'(//streamtape\.com/get_video\?[^\s"\'<>]+)', r.text)
        if m2:
            return _safe_extract_url("https:" + m2.group(1))
    except Exception:
        pass
    return None


def extract_jk_desu_mp4(iframe_html_or_url, referer="https://jkanime.net/", session=None):
    """Extrae el stream/video directo desde el reproductor interno de JKAnime (um.php / desu / nozomi)."""
    m_src = re.search(r'src=[\'"](https?://jkanime\.net/[^\'"]+)[\'"]', iframe_html_or_url)
    target_url = m_src.group(1) if m_src else iframe_html_or_url
    if not target_url.startswith("http"):
        return None
    req_headers = dict(HEADERS)
    req_headers["Referer"] = referer
    try:
        r = safe_http_get(target_url, headers=req_headers, stream=False, timeout=10, session=session)
        if r.status_code != 200:
            return None
        m = re.search(r'url:\s*[\'"](https?://[^\'"]+\.mp4[^\'"]*)[\'"]', r.text)
        if m:
            return _safe_extract_url(m.group(1))
        m2 = re.search(r'file:\s*[\'"](https?://[^\'"]+\.mp4[^\'"]*)[\'"]', r.text)
        if m2:
            return _safe_extract_url(m2.group(1))
    except Exception:
        pass
    return None
