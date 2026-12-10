"""
Pruebas unitarias de seguridad defensiva para el pipeline de descargas.
Cubre anti-SSRF, anti-Path Traversal, detección de ejecutables/malware por magic bytes,
validación de Content-Type, spoofing Unicode, nombres reservados de Windows y endurecimiento de descargas.
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from anime_downloader.core.downloader import download_file, verify_mp4_integrity
from anime_downloader.core.security import (
    SecurityError,
    ensure_safe_path,
    has_dangerous_magic_bytes,
    is_dangerous_content_type,
    is_valid_image_magic,
    is_valid_video_magic,
    sanitize_filename_strict,
    validate_download_url,
    validate_safe_directory,
)


class TestDownloadSecurity(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_block_ssrf_and_unsafe_url_schemes(self):
        unsafe_urls = [
            "file:///C:/Windows/win.ini",
            "ftp://example.com/video.mp4",
            "javascript:alert(1)",
            "http://localhost/video.mp4",
            "http://127.0.0.1:8080/video.mp4",
            "http://169.254.169.254/latest/meta-data/",
            "http://192.168.1.1/admin.mp4",
            "http://10.0.0.5/internal.mp4",
            "http://[::1]/loopback.mp4",
            "https://user:pass@example.com/video.mp4",
            "http://printer.local/video.mp4",
        ]
        for bad_url in unsafe_urls:
            with self.subTest(url=bad_url):
                with self.assertRaises(SecurityError):
                    validate_download_url(bad_url, resolve_dns=False)

        # Una URL pública válida con IP global debe ser aceptada
        self.assertEqual(
            validate_download_url("https://8.8.8.8/video.mp4", resolve_dns=False),
            "https://8.8.8.8/video.mp4",
        )

    def test_block_path_traversal_and_system_dirs(self):
        base = self.tmp_dir.name
        evil_target = os.path.join(base, "..", "..", "evil.mp4")
        with self.assertRaises(SecurityError):
            ensure_safe_path(base, evil_target, allowed_extensions={".mp4"})

        # Extensión ejecutable bloqueada aunque esté dentro de base
        exe_target = os.path.join(base, "video.exe")
        with self.assertRaises(SecurityError):
            ensure_safe_path(base, exe_target, allowed_extensions={".mp4"})

        # Ruta válida dentro de base con .mp4 permitida
        good_target = os.path.join(base, "Overlord - Cap 01.mp4")
        resolved = ensure_safe_path(base, good_target, allowed_extensions={".mp4"})
        self.assertTrue(resolved.endswith("Overlord - Cap 01.mp4"))

        # Directorios críticos del sistema bloqueados
        with self.assertRaises(SecurityError):
            validate_safe_directory(r"C:\Windows\System32")

    def test_sanitize_filename_against_rlo_and_reserved_names(self):
        # Spoofing con Right-To-Left Override (U+202E)
        spoofed = "Anime\u202e4pm.exe"
        clean = sanitize_filename_strict(spoofed)
        self.assertNotIn("\u202e", clean)

        # Nombres reservados de Windows
        self.assertEqual(sanitize_filename_strict("CON"), "_CON")
        self.assertEqual(sanitize_filename_strict("nul.txt"), "_nul.txt")

        # Traversal embebido
        self.assertNotIn("..", sanitize_filename_strict("../../malicious/name"))

    def test_magic_bytes_block_executables_and_archives_disguised_as_mp4(self):
        malicious_payloads = {
            "windows_exe_pe": b"MZ\x90\x00\x03\x00\x00\x00" + b"\x00" * (3 * 1024 * 1024),
            "linux_elf": b"\x7fELF\x02\x01\x01\x00" + b"\x00" * (3 * 1024 * 1024),
            "zip_jar_apk": b"PK\x03\x04\x14\x00\x00\x00" + b"\x00" * (3 * 1024 * 1024),
            "html_page": b"<!DOCTYPE html><html><script>alert(1)</script></html>" + b" " * (600 * 1024),
            "pdf_doc": b"%PDF-1.7\n..." + b"\x00" * (600 * 1024),
            "shell_script": b"#!/bin/bash\nrm -rf /" + b" " * (600 * 1024),
            "random_garbage": b"\x99\x88\x77\x66\x55\x44\x33\x22\x11\x00\xaa\xbb" + b"\x12" * (3 * 1024 * 1024),
        }
        for name, data in malicious_payloads.items():
            with self.subTest(payload=name):
                fpath = os.path.join(self.tmp_dir.name, f"{name}.mp4")
                with open(fpath, "wb") as f:
                    f.write(data)
                self.assertFalse(verify_mp4_integrity(fpath))

        # Video MP4 real (cabecera ISO BMFF ftyp)
        valid_mp4 = os.path.join(self.tmp_dir.name, "legit.mp4")
        with open(valid_mp4, "wb") as f:
            f.write(b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00isomiso2" + b"\x00" * (600 * 1024))
        self.assertTrue(verify_mp4_integrity(valid_mp4))
        self.assertTrue(is_valid_video_magic(b"\x1a\x45\xdf\xa3" + b"\x00" * 32))

    def test_image_magic_and_content_type_filters(self):
        self.assertTrue(is_valid_image_magic(b"\xff\xd8\xff\xe0" + b"\x00" * 32))
        self.assertTrue(is_valid_image_magic(b"\x89PNG\r\n\x1a\n" + b"\x00" * 32))
        self.assertFalse(is_valid_image_magic(b"<svg onload=alert(1)></svg>"))
        self.assertFalse(is_valid_image_magic(b"MZ\x90\x00" + b"\x00" * 32))

        self.assertTrue(is_dangerous_content_type("application/x-msdownload"))
        self.assertTrue(is_dangerous_content_type("text/html; charset=utf-8"))
        self.assertTrue(is_dangerous_content_type("application/javascript"))
        self.assertFalse(is_dangerous_content_type("video/mp4"))
        self.assertFalse(is_dangerous_content_type("application/octet-stream"))
        self.assertTrue(has_dangerous_magic_bytes(b"MZ\x90\x00"))

    def test_download_file_aborts_immediately_on_exe_first_chunk(self):
        dest_file = os.path.join(self.tmp_dir.name, "ep01.mp4")
        alerts = []

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.headers = {"Content-Type": "application/octet-stream", "Content-Length": str(1024 * 1024)}
        mock_resp.iter_content.return_value = [b"MZ\x90\x00" + b"\x00" * 4096]

        with patch("anime_downloader.core.downloader.safe_http_get", return_value=mock_resp):
            ok = download_file(
                "https://cdn.example.com/ep01.mp4",
                dest_file,
                base_dir=self.tmp_dir.name,
                security_callback=alerts.append,
            )

        self.assertFalse(ok)
        self.assertFalse(os.path.exists(dest_file))
        self.assertFalse(os.path.exists(dest_file + ".part"))
        self.assertTrue(any("Seguridad" in a for a in alerts))


if __name__ == "__main__":
    unittest.main()
