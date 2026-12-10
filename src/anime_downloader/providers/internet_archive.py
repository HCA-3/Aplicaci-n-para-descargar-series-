"""
Adaptador de proveedor para Internet Archive (https://archive.org).
Usa las APIs REST oficiales (advancedsearch.php + /metadata/{id}) con
`safe_http_get` (anti-SSRF + TLS estricto) para buscar y descargar legalmente
series de TV clásicas, cine, caricaturas, documentales y cursos en MP4 directo.
"""

import re
from urllib.parse import quote

import requests

from anime_downloader.config import HEADERS, MEDIA_CATEGORIES
from anime_downloader.core.security import safe_http_get


def _natural_sort_key(text):
    """Ordena episodios de forma natural (s01e01, ep2, ep10 en lugar de ep10 antes de ep2)."""
    return [int(tok) if tok.isdigit() else tok.lower() for tok in re.split(r"(\d+)", text or "")]


class InternetArchiveProvider:
    """Proveedor oficial de contenido multimedia abierto en Internet Archive."""

    SEARCH_URL = "https://archive.org/advancedsearch.php"
    METADATA_URL = "https://archive.org/metadata"
    DOWNLOAD_URL = "https://archive.org/download"
    THUMB_URL = "https://archive.org/services/img"

    def __init__(self, session=None):
        self.session = session or requests.Session()
        self._metadata_cache = {}  # identifier -> list[(ep_num, filename, size)]

    def _run_search(self, lucene_query, rows=20, sort="downloads desc"):
        """Ejecuta una búsqueda contra la API oficial de Internet Archive."""
        full_q = f"({lucene_query}) AND mediatype:movies AND format:MPEG4"
        params = [
            ("q", full_q),
            ("fl[]", "identifier"),
            ("fl[]", "title"),
            ("fl[]", "year"),
            ("fl[]", "downloads"),
            ("fl[]", "mediatype"),
            ("sort[]", sort),
            ("rows", str(rows)),
            ("page", "1"),
            ("output", "json"),
        ]
        try:
            r = self.session.get(self.SEARCH_URL, params=params, headers=HEADERS, timeout=14, verify=True)
            if r.status_code != 200:
                return []
            return r.json().get("response", {}).get("docs", [])
        except Exception:
            return []

    def _doc_to_item(self, doc, category_name="📺 Series de TV Clásicas", subgenre="Populares"):
        identifier = str(doc.get("identifier") or "").strip()
        raw_title = doc.get("title")
        if isinstance(raw_title, list):
            raw_title = raw_title[0] if raw_title else identifier
        title = str(raw_title or identifier).strip()
        year = doc.get("year")
        if isinstance(year, list):
            year = year[0] if year else ""
        if year and str(year) not in title:
            display_title = f"{title} ({year})"
        else:
            display_title = title

        cat_cfg = MEDIA_CATEGORIES.get(category_name, {})
        folder_prefix = cat_cfg.get("folder_name", "Series de TV")

        return {
            "title": display_title,
            "slug": identifier,
            "archive_id": identifier,
            "category": category_name,
            "category_folder": folder_prefix,
            "genre": subgenre,
            "type": "Película" if cat_cfg.get("id") == "movies" else "Serie",
            "url": f"https://archive.org/details/{identifier}",
            "image": f"{self.THUMB_URL}/{identifier}",
            "source": "Internet Archive",
            "provider": "archive",
        }

    def search(self, query, category_name=None, limit=20):
        """Busca series, películas, caricaturas, documentales o cursos en Internet Archive."""
        clean_q = re.sub(r'["\\()]+', " ", (query or "").strip()).strip()
        if not clean_q:
            return []

        cat_cfg = MEDIA_CATEGORIES.get(category_name or "", {})
        base_q = cat_cfg.get("base_query", "")
        if base_q:
            lucene_q = f'({base_q}) AND (title:("{clean_q}") OR subject:("{clean_q}") OR "{clean_q}")'
        else:
            lucene_q = f'title:("{clean_q}") OR subject:("{clean_q}") OR "{clean_q}"'

        docs = self._run_search(lucene_q, rows=limit)
        if not docs and base_q:
            # Si la colección estricta no dio resultados, ampliar a todo el archivo de video
            docs = self._run_search(f'title:("{clean_q}") OR "{clean_q}"', rows=limit)

        target_cat = category_name if (category_name and cat_cfg.get("provider") == "archive") else "📺 Series de TV Clásicas"
        results = []
        seen_ids = set()
        for doc in docs:
            ident = doc.get("identifier")
            if not ident or ident in seen_ids:
                continue
            seen_ids.add(ident)
            results.append(self._doc_to_item(doc, category_name=target_cat, subgenre="Búsqueda"))
        return results

    def get_by_category(self, category_name, subgenre_name, limit=5):
        """Obtiene los mejores títulos (más descargados) de una categoría y subgénero."""
        cat_cfg = MEDIA_CATEGORIES.get(category_name, {})
        subgenres = cat_cfg.get("subgenres", {})
        lucene_q = subgenres.get(subgenre_name) or cat_cfg.get("base_query") or "collection:(classic_tv)"

        docs = self._run_search(lucene_q, rows=max(limit * 3, 12))
        results = []
        seen_ids = set()
        for doc in docs:
            ident = doc.get("identifier")
            if not ident or ident in seen_ids:
                continue
            seen_ids.add(ident)
            results.append(self._doc_to_item(doc, category_name=category_name, subgenre=subgenre_name))
        return results

    def _fetch_mp4_entries(self, identifier):
        """
        Obtiene los archivos .mp4 reales de un ítem en Internet Archive y deduplica
        versiones derivadas (ej. evita bajar _512kb.mp4 si existe el .mp4 principal).
        Retorna: lista ordenada de tuplas (ep_num, filename, size_bytes)
        """
        if not identifier:
            return []
        if identifier in self._metadata_cache:
            return self._metadata_cache[identifier]

        meta_url = f"{self.METADATA_URL}/{quote(identifier)}"
        try:
            r = safe_http_get(meta_url, headers=HEADERS, stream=False, timeout=14, session=self.session)
            if r.status_code != 200:
                return []
            files = r.json().get("files", [])
        except Exception:
            return []

        raw_mp4s = []
        for f in files:
            fname = f.get("name", "")
            if not fname.lower().endswith(".mp4"):
                continue
            # Ignorar vistas previas diminutas / thumbnails / archivos ocultos
            if fname.startswith(".") or "__ia_thumb" in fname.lower():
                continue
            try:
                size_b = int(f.get("size") or 0)
            except ValueError:
                size_b = 0
            # Ignorar clips de menos de 512 KB
            if size_b and size_b < 512 * 1024:
                continue
            raw_mp4s.append((fname, size_b, f.get("source", "")))

        if not raw_mp4s:
            return []

        # Deduplicar versiones _512kb.mp4 si existe el mismo video en calidad completa
        by_stem = {}
        for fname, size_b, src in raw_mp4s:
            stem = re.sub(r"(?:_512kb|_256kb|_archive)?\.mp4$", "", fname, flags=re.IGNORECASE).lower()
            prev = by_stem.get(stem)
            if not prev:
                by_stem[stem] = (fname, size_b, src)
            else:
                # Preferir el archivo original o el de mayor tamaño/calidad
                if (src == "original" and prev[2] != "original") or size_b > prev[1]:
                    by_stem[stem] = (fname, size_b, src)

        ordered = sorted(by_stem.values(), key=lambda x: _natural_sort_key(x[0]))
        entries = [(idx, fname, size_b) for idx, (fname, size_b, _) in enumerate(ordered, start=1)]
        self._metadata_cache[identifier] = entries
        return entries

    def get_episodes(self, item):
        """Retorna la lista numerada de episodios/videos disponibles para el ítem."""
        identifier = item.get("archive_id") or item.get("slug")
        entries = self._fetch_mp4_entries(identifier)
        if not entries:
            return [1]
        item["archive_files"] = {ep_num: fname for ep_num, fname, _ in entries}
        return [ep_num for ep_num, _, _ in entries]

    def iter_episode_candidates(self, item, ep_num):
        """Genera el enlace directo .mp4 oficial de Internet Archive para el episodio solicitado."""
        identifier = item.get("archive_id") or item.get("slug")
        if not identifier:
            return
        files_map = item.get("archive_files")
        if not files_map:
            self.get_episodes(item)
            files_map = item.get("archive_files") or {}

        fname = files_map.get(ep_num)
        if not fname and len(files_map) == 1:
            fname = next(iter(files_map.values()))
        if not fname:
            return

        # Codificar cada segmento de la ruta conservando '/' si el archivo está en subcarpeta del ítem
        encoded_file = "/".join(quote(part, safe="") for part in fname.split("/"))
        direct_url = f"{self.DOWNLOAD_URL}/{quote(identifier)}/{encoded_file}"
        yield (direct_url, "Internet Archive (MP4 Oficial)", HEADERS)
