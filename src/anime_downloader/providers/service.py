"""
Servicio unificado de proveedores (JKAnime + TioAnime + AnimeFLV).
Orquesta búsquedas combinadas, descubrimiento completo de franquicias
y failover perezoso entre proveedores y servidores de video.
"""

import re
import requests

from anime_downloader.config import ANIME_GENRES, DEFAULT_CATEGORY_NAME, MEDIA_CATEGORIES
from anime_downloader.core.agent import AnimeOrganizerAgent
from anime_downloader.providers.animeflv import AnimeFLVScraper
from anime_downloader.providers.internet_archive import InternetArchiveProvider
from anime_downloader.providers.jkanime import JKAnimeScraper
from anime_downloader.providers.tioanime import TioAnimeScraper

_DEFAULT_AGENT = None


def _get_default_agent():
    global _DEFAULT_AGENT
    if _DEFAULT_AGENT is None:
        _DEFAULT_AGENT = AnimeOrganizerAgent()
    return _DEFAULT_AGENT


def classify_anime_subfolder(title, anime_type=""):
    """
    Determina la subcarpeta adecuada según si es una temporada, película, OVA o especial,
    apoyándose en el Agente Inteligente entrenado.
    """
    try:
        return _get_default_agent().classify_subfolder(title, anime_type)
    except Exception:
        return "Temporada 1"


class UnifiedAnimeService:
    """
    Servicio unificado impulsado por el Agente Inteligente que combina JKAnime,
    TioAnime y AnimeFLV para descubrir temporadas, películas y OVAs de cada serie
    y resolver enlaces directos de descarga con failover automático.
    """

    def __init__(self, agent=None):
        self.session = requests.Session()
        self.jk = JKAnimeScraper(self.session)
        self.tio = TioAnimeScraper(self.session)
        self.flv = AnimeFLVScraper(self.session)
        self.archive = InternetArchiveProvider(self.session)
        self.agent = agent or _get_default_agent()

    def abort_active_requests(self):
        """
        Cierra de inmediato las conexiones HTTP en curso y renueva la sesión
        para que cualquier cancelación del usuario sea instantánea.
        """
        try:
            self.session.close()
        except Exception:
            pass
        self.session = requests.Session()
        self.jk.session = self.session
        self.tio.session = self.session
        self.flv.session = self.session
        self.archive.session = self.session

    @staticmethod
    def _is_archive_item(item):
        return bool(
            item
            and (
                item.get("provider") == "archive"
                or item.get("archive_id")
                or item.get("source") == "Internet Archive"
            )
        )

    def search(self, query, category=None):
        """
        Busca en la categoría seleccionada:
        - Anime: JKAnime + TioAnime + AnimeFLV
        - Otras categorías (Series de TV, Cine, Caricaturas, Documentales, Educación): Internet Archive
        - Todas las Categorías / None con modo mixto: combina Anime + Internet Archive
        """
        cat_cfg = MEDIA_CATEGORIES.get(category or "", {})
        provider_type = cat_cfg.get("provider")

        if provider_type == "archive":
            return self.archive.search(query, category_name=category, limit=25)

        results = []
        by_norm_title = {}

        for item in self.jk.search(query):
            norm_t = self.agent._clean_string(item["title"])
            item["jk_slug"] = item["slug"]
            item["sources"] = ["JKAnime"]
            by_norm_title[norm_t] = item
            results.append(item)

        for item in self.tio.search(query):
            norm_t = self.agent._clean_string(item["title"])
            if norm_t in by_norm_title:
                existing = by_norm_title[norm_t]
                existing["tio_slug"] = item["slug"]
                if not existing.get("image") and item.get("image"):
                    existing["image"] = item["image"]
                if "TioAnime" not in existing.get("sources", []):
                    existing.setdefault("sources", []).append("TioAnime")
                existing["source"] = " + ".join(existing["sources"])
            else:
                item["tio_slug"] = item["slug"]
                item["sources"] = ["TioAnime"]
                by_norm_title[norm_t] = item
                results.append(item)

        for item in self.flv.search(query):
            norm_t = self.agent._clean_string(item["title"])
            if norm_t in by_norm_title:
                existing = by_norm_title[norm_t]
                existing["flv_slug"] = item["slug"]
                if not existing.get("image") and item.get("image"):
                    existing["image"] = item["image"]
                if "AnimeFLV" not in existing.get("sources", []):
                    existing.setdefault("sources", []).append("AnimeFLV")
                existing["source"] = " + ".join(existing["sources"])
            else:
                item["flv_slug"] = item["slug"]
                item["sources"] = ["AnimeFLV"]
                by_norm_title[norm_t] = item
                results.append(item)

        # Si el usuario eligió buscar en todas las categorías, incluir también resultados de Internet Archive
        if category == "🌐 Todas las Categorías":
            for item in self.archive.search(query, category_name=None, limit=12):
                results.append(item)

        return results

    def get_by_genre(
        self,
        genre_name_or_code,
        limit=5,
        agent=None,
        dest_dir=None,
        skip_existing=True,
        on_skip=None,
        should_stop=None,
        category=DEFAULT_CATEGORY_NAME,
    ):
        """
        Obtiene series/películas/documentales según la categoría y género especificados,
        usando el Agente IA para evitar títulos repetidos o ya descargados.
        """
        if should_stop and should_stop():
            return []

        active_agent = agent or self.agent
        cat_cfg = MEDIA_CATEGORIES.get(category or DEFAULT_CATEGORY_NAME, {})

        if cat_cfg.get("provider") == "archive":
            raw_candidates = self.archive.get_by_category(category, genre_name_or_code, limit=limit)
        else:
            code = ANIME_GENRES.get(genre_name_or_code, genre_name_or_code.lower())
            raw_candidates = []
            tio_list = self.tio.get_by_genre(code, limit=limit * 3)
            if should_stop and should_stop():
                return []
            jk_list = self.jk.get_by_genre(code, limit=limit * 3)
            if should_stop and should_stop():
                return []

            max_len = max(len(tio_list), len(jk_list))
            for i in range(max_len):
                if i < len(jk_list):
                    raw_candidates.append(jk_list[i])
                if i < len(tio_list):
                    raw_candidates.append(tio_list[i])

        selected_animes = []
        seen_franchises = set()

        for cand in raw_candidates:
            title = cand["title"]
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
        canonical_name = self.agent.extract_canonical_franchise(base_title or base_slug.replace("-", " "))
        norm_canonical = self.agent._clean_string(canonical_name)

        collected_by_key = {}

        def _merge_candidate(cand, is_direct_relation=False):
            c_title = cand.get("title", "").strip()
            if not c_title:
                return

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
            subfolder = self.agent.classify_subfolder(c_title, cand.get("type", ""))

            c_type = cand.get("type", "TV")
            if subfolder == "Películas":
                c_type = "Película"
            elif subfolder == "OVAs":
                c_type = "OVA"
            elif subfolder == "Especiales":
                c_type = "Especial"

            match_key = None
            c_slug = cand.get("slug")
            for k, existing in collected_by_key.items():
                if k == norm_title:
                    match_key = k
                    break
                if c_slug and c_slug in (existing.get("slug"), existing.get("jk_slug"), existing.get("tio_slug")):
                    match_key = k
                    break
                if cand.get("jk_slug") and existing.get("jk_slug") == cand.get("jk_slug"):
                    match_key = k
                    break
                if cand.get("tio_slug") and existing.get("tio_slug") == cand.get("tio_slug"):
                    match_key = k
                    break
                if subfolder.startswith("Temporada ") and existing.get("subfolder") == subfolder:
                    match_key = k
                    break

            if match_key:
                entry = collected_by_key[match_key]
                if cand.get("jk_slug") and not entry.get("jk_slug"):
                    entry["jk_slug"] = cand["jk_slug"]
                if cand.get("tio_slug") and not entry.get("tio_slug"):
                    entry["tio_slug"] = cand["tio_slug"]
                if cand.get("genre") and not entry.get("genre"):
                    entry["genre"] = cand["genre"]
                if cand.get("source") == "JKAnime" and "JKAnime" not in entry["sources"]:
                    entry["sources"].append("JKAnime")
                if cand.get("source") == "TioAnime" and "TioAnime" not in entry["sources"]:
                    entry["sources"].append("TioAnime")
                entry["source"] = " + ".join(entry["sources"])
            else:
                src = cand.get("source", "JKAnime")
                collected_by_key[norm_title] = {
                    "title": c_title,
                    "slug": cand.get("slug"),
                    "jk_slug": cand.get("jk_slug") or (cand.get("slug") if src == "JKAnime" else None),
                    "tio_slug": cand.get("tio_slug") or (cand.get("slug") if src == "TioAnime" else None),
                    "type": c_type,
                    "genre": cand.get("genre", ""),
                    "subfolder": subfolder,
                    "is_main": (subfolder == "Temporada 1"),
                    "sources": [src],
                    "source": src,
                }

        for item in self.jk.get_franchise(base_slug):
            _merge_candidate(item, is_direct_relation=True)

        for item in self.tio.get_franchise(base_slug):
            _merge_candidate(item, is_direct_relation=True)

        for item in self.jk.search(canonical_name):
            _merge_candidate(item, is_direct_relation=False)

        for item in self.tio.search(canonical_name):
            _merge_candidate(item, is_direct_relation=False)

        if not collected_by_key:
            sub = self.agent.classify_subfolder(base_title or base_slug)
            return [
                {
                    "title": base_title or base_slug.replace("-", " ").title(),
                    "slug": base_slug,
                    "jk_slug": base_slug,
                    "tio_slug": base_slug,
                    "type": "TV",
                    "subfolder": sub,
                    "is_main": True,
                    "sources": ["JKAnime", "TioAnime"],
                    "source": "JKAnime + TioAnime",
                }
            ]

        def _sort_key(entry):
            sf = entry.get("subfolder", "Temporada 1")
            m = re.search(r"Temporada\s*(\d+)", sf)
            if m:
                return (0, int(m.group(1)), entry["title"])
            if "Temporada Final" in sf:
                return (1, 99, entry["title"])
            if sf == "Películas":
                return (2, 0, entry["title"])
            if sf == "OVAs":
                return (3, 0, entry["title"])
            return (4, 0, entry["title"])

        return sorted(collected_by_key.values(), key=_sort_key)

    def _ensure_cross_site_slugs(self, anime_item):
        """Resuelve slugs equivalentes entre JKAnime y TioAnime automáticamente."""
        title = anime_item.get("title", "")
        slug = anime_item.get("slug", "")
        norm_target = self.agent._clean_string(title)

        if not anime_item.get("jk_slug"):
            jk_matches = self.jk.search(title)
            for m in jk_matches:
                if self.agent._clean_string(m["title"]) == norm_target:
                    anime_item["jk_slug"] = m["slug"]
                    break
            if not anime_item.get("jk_slug") and jk_matches:
                target_sub = self.agent.classify_subfolder(title, anime_item.get("type", ""))
                for m in jk_matches:
                    if self.agent.classify_subfolder(m["title"], m.get("type", "")) == target_sub:
                        anime_item["jk_slug"] = m["slug"]
                        break
            if not anime_item.get("jk_slug"):
                anime_item["jk_slug"] = slug

        if not anime_item.get("tio_slug"):
            tio_matches = self.tio.search(title)
            for m in tio_matches:
                if self.agent._clean_string(m["title"]) == norm_target:
                    anime_item["tio_slug"] = m["slug"]
                    break
            if not anime_item.get("tio_slug") and tio_matches:
                target_sub = self.agent.classify_subfolder(title, anime_item.get("type", ""))
                for m in tio_matches:
                    if self.agent.classify_subfolder(m["title"], m.get("type", "")) == target_sub:
                        anime_item["tio_slug"] = m["slug"]
                        break
            if not anime_item.get("tio_slug"):
                anime_item["tio_slug"] = slug

    def get_episodes(self, anime_item):
        """
        Consulta las fuentes correspondientes (Internet Archive o JKAnime/TioAnime/AnimeFLV)
        para obtener la lista completa de capítulos/videos disponibles.
        """
        if self._is_archive_item(anime_item):
            return self.archive.get_episodes(anime_item)

        self._ensure_cross_site_slugs(anime_item)
        jk_slug = anime_item.get("jk_slug") or anime_item.get("slug")
        tio_slug = anime_item.get("tio_slug") or anime_item.get("slug")
        flv_slug = anime_item.get("flv_slug") or anime_item.get("slug")

        ep_set = set()

        if tio_slug:
            tio_eps = self.tio.get_anime_details(tio_slug)
            if tio_eps:
                ep_set.update(tio_eps)

        if jk_slug:
            jk_count = self.jk.get_anime_details(jk_slug)
            if jk_count > 0:
                ep_set.update(range(1, jk_count + 1))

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
        (Internet Archive o JKAnime, TioAnime, AnimeFLV) y servidores.
        """
        if self._is_archive_item(anime_item):
            yield from self.archive.iter_episode_candidates(anime_item, ep_num)
            return

        base_slug = anime_item.get("slug", "")
        jk_slug = anime_item.get("jk_slug") or base_slug
        tio_slug = anime_item.get("tio_slug") or base_slug

        seen_urls = set()
        yielded_any = False
        prefer_jk = anime_item.get("source", "").startswith("JKAnime")

        # 1. Proveedor principal
        primary_fn = self.jk.iter_episode_candidates if prefer_jk else self.tio.iter_episode_candidates
        primary_slug = jk_slug if prefer_jk else tio_slug
        if primary_slug:
            for cand in primary_fn(primary_slug, ep_num):
                if cand[0] not in seen_urls:
                    seen_urls.add(cand[0])
                    yielded_any = True
                    yield cand

        # 2. Proveedor secundario
        self._ensure_cross_site_slugs(anime_item)
        jk_slug = anime_item.get("jk_slug") or base_slug
        tio_slug = anime_item.get("tio_slug") or base_slug
        flv_slug = anime_item.get("flv_slug") or base_slug

        secondary_fn = self.tio.iter_episode_candidates if prefer_jk else self.jk.iter_episode_candidates
        secondary_slug = tio_slug if prefer_jk else jk_slug
        if secondary_slug:
            for cand in secondary_fn(secondary_slug, ep_num):
                if cand[0] not in seen_urls:
                    seen_urls.add(cand[0])
                    yielded_any = True
                    yield cand

        # 3. Tercera fuente (AnimeFLV)
        if not anime_item.get("flv_slug") and anime_item.get("title"):
            norm_t = self.agent._clean_string(anime_item["title"])
            for m in self.flv.search(anime_item["title"]):
                if self.agent._clean_string(m["title"]) == norm_t:
                    flv_slug = m["slug"]
                    anime_item["flv_slug"] = flv_slug
                    break

        if flv_slug:
            for cand in self.flv.get_episode_candidates(flv_slug, ep_num):
                if cand[0] not in seen_urls:
                    seen_urls.add(cand[0])
                    yielded_any = True
                    yield cand

        # 4. Rescate profundo por título canónico en las 3 fuentes
        if not yielded_any and anime_item.get("title"):
            title = anime_item["title"]
            canon = self.agent.extract_canonical_franchise(title)
            target_sub = anime_item.get("subfolder") or self.agent.classify_subfolder(title, anime_item.get("type", ""))

            for query_var in {title, canon}:
                if not query_var:
                    continue
                for scraper in [self.jk, self.tio, self.flv]:
                    for res in scraper.search(query_var):
                        res_sub = self.agent.classify_subfolder(res["title"], res.get("type", ""))
                        if res_sub == target_sub:
                            for cand in scraper.get_episode_candidates(res["slug"], ep_num):
                                if cand[0] not in seen_urls:
                                    seen_urls.add(cand[0])
                                    yield cand

    def resolve_all_download_candidates(self, anime_item, ep_num):
        """Recopila todos los candidatos priorizando HTTP directo antes de yt-dlp."""
        all_candidates = list(self.iter_download_candidates(anime_item, ep_num))
        direct_http = [c for c in all_candidates if not c[0].startswith("ytdlp://")]
        ytdlp_fallbacks = [c for c in all_candidates if c[0].startswith("ytdlp://")]
        return direct_http + ytdlp_fallbacks

    def resolve_download_url(self, anime_item, ep_num):
        """Devuelve el primer candidato disponible."""
        for cand in self.iter_download_candidates(anime_item, ep_num):
            return cand
        return None
