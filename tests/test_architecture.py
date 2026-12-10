"""
Pruebas unitarias de arquitectura, dominio (Agente IA y Descargador) y proveedores.
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path

# Asegurar que src/ esté disponible en sys.path
PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from anime_downloader.config import ANIME_GENRES, MEMORY_FILE, PROJECT_ROOT as CFG_ROOT
from anime_downloader.core.agent import AnimeOrganizerAgent
from anime_downloader.core.downloader import format_eta, sanitize_filename, verify_mp4_integrity
from anime_downloader.providers.service import UnifiedAnimeService, classify_anime_subfolder


class TestArchitectureAndCore(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.mem_file = os.path.join(self.tmp_dir.name, "test_memory.json")
        self.agent = AnimeOrganizerAgent(memory_path=self.mem_file)

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_config_paths_and_genres(self):
        self.assertEqual(CFG_ROOT, PROJECT_ROOT)
        self.assertEqual(MEMORY_FILE.parent, PROJECT_ROOT)
        self.assertIn("Acción", ANIME_GENRES)
        self.assertGreaterEqual(len(ANIME_GENRES), 35)

    def test_agent_canonical_franchise_aliases(self):
        self.assertEqual(
            self.agent.extract_canonical_franchise("Attack on Titan: The Final Season Part 2"),
            "Shingeki no Kyojin",
        )
        self.assertEqual(
            self.agent.extract_canonical_franchise("Demon Slayer: Mugen Train Movie"),
            "Kimetsu no Yaiba",
        )
        self.assertEqual(
            self.agent.extract_canonical_franchise("Overlord III"),
            "Overlord",
        )

    def test_agent_subfolder_classification(self):
        self.assertEqual(self.agent.classify_subfolder("Overlord III", "TV"), "Temporada 3")
        self.assertEqual(self.agent.classify_subfolder("Kimetsu no Yaiba Movie", "Película"), "Películas")
        self.assertEqual(self.agent.classify_subfolder("Shingeki no Kyojin OVA", "OVA"), "OVAs")
        self.assertEqual(classify_anime_subfolder("Solo Leveling Season 2"), "Temporada 2")

    def test_downloader_utilities_and_mp4_integrity(self):
        self.assertEqual(sanitize_filename('Anime: Cap 01? "Sub"*'), "Anime Cap 01 Sub")
        self.assertEqual(format_eta(75), "01m 15s")
        self.assertEqual(format_eta(42), "42s")

        # Un archivo HTML disfrazado de .mp4 debe ser rechazado
        fake_mp4 = os.path.join(self.tmp_dir.name, "fake.mp4")
        with open(fake_mp4, "wb") as f:
            f.write(b"<!DOCTYPE html><html><body>Error 404</body></html>" + b"0" * (600 * 1024))
        self.assertFalse(verify_mp4_integrity(fake_mp4))

        # Un archivo binario con cabecera ISO Base Media (ftyp) y >512 KB debe ser válido
        valid_mp4 = os.path.join(self.tmp_dir.name, "valid.mp4")
        with open(valid_mp4, "wb") as f:
            f.write(b"\x00\x00\x00\x18ftypmp42" + b"\x00" * (600 * 1024))
        self.assertTrue(verify_mp4_integrity(valid_mp4))

    def test_agent_genre_directory_and_no_duplicates(self):
        dest = os.path.join(self.tmp_dir.name, "downloads")
        f_dir, canon, genre = self.agent.resolve_franchise_directory("Overlord", dest, genre_hint="Acción")
        self.assertEqual(canon, "Overlord")
        self.assertEqual(genre, "Acción")
        self.assertTrue(os.path.isdir(f_dir))

        # Crear un episodio válido dentro de Acción/Overlord/Temporada 1
        t1_dir = os.path.join(f_dir, "Temporada 1")
        os.makedirs(t1_dir, exist_ok=True)
        ep1_path = os.path.join(t1_dir, "Overlord - Cap 01 [Sub Español].mp4")
        with open(ep1_path, "wb") as f:
            f.write(b"\x00\x00\x00\x18ftypmp42" + b"\x00" * (1100 * 1024))

        # Si luego buscamos Overlord bajo otro género (Fantasía), debe detectar que ya existe y reutilizar su carpeta
        exists, found_name, ep_count = self.agent.is_anime_already_downloaded("Overlord II", dest)
        self.assertTrue(exists)
        self.assertEqual(found_name, "Overlord")
        self.assertEqual(ep_count, 1)

        f_dir2, _, _ = self.agent.resolve_franchise_directory("Overlord II", dest, genre_hint="Fantasía")
        self.assertEqual(os.path.normcase(f_dir2), os.path.normcase(f_dir))

    def test_unified_service_instantiation(self):
        service = UnifiedAnimeService(agent=self.agent)
        self.assertIsNotNone(service.jk)
        self.assertIsNotNone(service.tio)
        self.assertIsNotNone(service.flv)
        self.assertIsNotNone(service.archive)

    def test_multi_category_catalog_and_archive_provider(self):
        from anime_downloader.config import MEDIA_CATEGORIES
        from anime_downloader.providers.internet_archive import InternetArchiveProvider

        self.assertGreaterEqual(len(MEDIA_CATEGORIES), 6)
        self.assertIn("🎌 Anime (Sub Español)", MEDIA_CATEGORIES)
        self.assertIn("📺 Series de TV Clásicas", MEDIA_CATEGORIES)
        self.assertIn("🎬 Cine y Películas", MEDIA_CATEGORIES)
        self.assertIn("🎞️ Dibujos Animados", MEDIA_CATEGORIES)
        self.assertIn("🌍 Documentales y Ciencia", MEDIA_CATEGORIES)
        self.assertIn("🎓 Cursos y Educación", MEDIA_CATEGORIES)

        provider = InternetArchiveProvider()
        sample_item = provider._doc_to_item(
            {"identifier": "theloneranger_201705", "title": "The Lone Ranger", "year": "1949"},
            category_name="📺 Series de TV Clásicas",
            subgenre="Western",
        )
        self.assertEqual(sample_item["provider"], "archive")
        self.assertEqual(sample_item["category_folder"], "Series de TV")
        self.assertTrue(sample_item["image"].startswith("https://archive.org/services/img/"))

    def test_themes_catalog_and_custom_accent(self):
        from anime_downloader.ui.themes import DEFAULT_THEME_NAME, get_theme, get_theme_names

        names = get_theme_names()
        self.assertIn(DEFAULT_THEME_NAME, names)
        self.assertGreaterEqual(len(names), 8)

        required_keys = {
            "bg_base", "bg_color", "card_color", "card_alt", "card_border",
            "fg_color", "fg_muted", "accent_color", "accent_hover", "accent_fg",
            "success_color", "danger_color", "warning_color",
        }
        for name in names:
            palette = get_theme(name)
            self.assertTrue(required_keys.issubset(palette.keys()))

        custom = get_theme("Sakura Claro", custom_accent="#ff00aa")
        self.assertEqual(custom["accent_color"], "#ff00aa")
        self.assertIn(custom["accent_fg"], ("#11111b", "#ffffff"))

    def test_i18n_translations_and_helpers(self):
        from anime_downloader.ui.i18n import (
            DEFAULT_LANGUAGE,
            LANGUAGES,
            TRANSLATIONS,
            get_language_code,
            get_language_label,
            get_language_labels,
            tr,
        )

        self.assertEqual(DEFAULT_LANGUAGE, "es")
        self.assertEqual(set(LANGUAGES.keys()), {"es", "en", "pt"})
        self.assertEqual(len(get_language_labels()), 3)
        self.assertEqual(get_language_code("🇺🇸 English"), "en")
        self.assertEqual(get_language_code("pt"), "pt")
        self.assertEqual(get_language_label("en"), "🇺🇸 English")

        es_keys = set(TRANSLATIONS["es"].keys())
        for lang_code in ("en", "pt"):
            self.assertEqual(set(TRANSLATIONS[lang_code].keys()), es_keys)
            self.assertTrue(tr("tab_settings", lang=lang_code))

        self.assertIn("English", tr("toast_lang_changed", lang="en", language="🇺🇸 English"))

    def test_settings_config_security_limits_and_reset(self):
        from anime_downloader.core import security as sec

        orig_max = sec.MAX_VIDEO_SIZE_BYTES
        orig_min = sec.MIN_FREE_DISK_BYTES
        try:
            sec.configure_security_limits(max_video_gb=6, min_free_disk_mb=512)
            self.assertEqual(sec.MAX_VIDEO_SIZE_BYTES, 6 * 1024 * 1024 * 1024)
            self.assertEqual(sec.MIN_FREE_DISK_BYTES, 512 * 1024 * 1024)

            # Clamping defensivo en extremos
            sec.configure_security_limits(max_video_gb=999, min_free_disk_mb=1)
            self.assertEqual(sec.MAX_VIDEO_SIZE_BYTES, 16 * 1024 * 1024 * 1024)
            self.assertEqual(sec.MIN_FREE_DISK_BYTES, 64 * 1024 * 1024)
        finally:
            sec.MAX_VIDEO_SIZE_BYTES = orig_max
            sec.MIN_FREE_DISK_BYTES = orig_min

        cfg = self.agent.get_user_config()
        self.assertEqual(cfg["language"], "es")
        self.assertTrue(cfg["download_covers"])
        self.assertTrue(cfg["strict_mp4_security"])

        self.agent.update_user_config(language="en", max_video_gb=8, download_covers=False)
        self.assertEqual(self.agent.get_user_config()["language"], "en")
        self.assertEqual(self.agent.get_user_config()["max_video_gb"], 8)

        self.agent.set_episode_watched("Overlord", "Temporada 1", 1, watched=True)
        self.assertTrue(self.agent.is_episode_watched("Overlord", "Temporada 1", 1))
        self.agent.clear_watched_history()
        self.assertFalse(self.agent.is_episode_watched("Overlord", "Temporada 1", 1))

        reset_cfg = self.agent.reset_user_config()
        self.assertEqual(reset_cfg["language"], "es")
        self.assertEqual(reset_cfg["max_video_gb"], 4)
        self.assertTrue(reset_cfg["download_covers"])


if __name__ == "__main__":
    unittest.main()
