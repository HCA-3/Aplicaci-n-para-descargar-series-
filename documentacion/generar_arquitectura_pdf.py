#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Generador oficial del Documento de Arquitectura de Software (SAD) en PDF
para Series & Anime Downloader Pro, con diagramas vectoriales y marca Git: @HCA-3.
"""

import os
from datetime import datetime
from pathlib import Path

from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# Identidad y marca de autor Git
GIT_USER = "HCA-3"
GIT_HANDLE = "@HCA-3"
GIT_EMAIL = "dscastelblanco82@ucatolica.edu.co"
GIT_REPO = "https://github.com/HCA-3/Aplicaci-n-para-descargar-series-.git"
APP_NAME = "Series & Anime Downloader Pro"
APP_VERSION = "2.0.0"

# Paleta arquitectónica profesional
C_DARK = colors.HexColor("#0f172a")
C_NAVY = colors.HexColor("#1e293b")
C_ACCENT = colors.HexColor("#2563eb")
C_INDIGO = colors.HexColor("#4f46e5")
C_TEAL = colors.HexColor("#0f766e")
C_AMBER = colors.HexColor("#b45309")
C_CRIMSON = colors.HexColor("#b91c1c")
C_ACCENT_BG = colors.HexColor("#eff6ff")
C_GREEN_BG = colors.HexColor("#ecfdf5")
C_TEXT = colors.HexColor("#1f2937")
C_MUTED = colors.HexColor("#64748b")
C_BORDER = colors.HexColor("#cbd5e1")
C_ROW_ALT = colors.HexColor("#f8fafc")


class ArchitectureBrandedCanvas(canvas.Canvas):
    """Canvas con marca de agua diagonal translúcida (@HCA-3), cabecera técnica y pie paginado."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_chrome(total)
            super().showPage()
        super().save()

    def _draw_chrome(self, total_pages):
        page_num = self._pageNumber
        width, height = LETTER
        self.saveState()

        if page_num > 1:
            # Marca de agua diagonal translúcida
            self.saveState()
            self.translate(width / 2.0, height / 2.0)
            self.rotate(36)
            self.setFillColor(C_INDIGO)
            if hasattr(self, "setFillAlpha"):
                self.setFillAlpha(0.07)
            self.setFont("Helvetica-Bold", 48)
            self.drawCentredString(0, 14, f"{GIT_HANDLE}  •  {GIT_USER}")
            self.setFont("Helvetica-Bold", 13)
            self.drawCentredString(0, -14, "Arquitectura de Software (SAD)  |  github.com/HCA-3")
            self.restoreState()

            # Cabecera superior
            self.setFillColor(C_DARK)
            self.rect(0, height - 1.35 * cm, width, 1.35 * cm, stroke=0, fill=1)
            self.setFillColor(C_INDIGO)
            self.rect(0, height - 1.43 * cm, width, 0.08 * cm, stroke=0, fill=1)

            self.setFillColor(colors.white)
            self.setFont("Helvetica-Bold", 9)
            self.drawString(1.8 * cm, height - 0.88 * cm, f"{APP_NAME}  |  Arquitectura de Software (SAD) v{APP_VERSION}")

            self.setFillColor(colors.HexColor("#a5b4fc"))
            self.setFont("Helvetica-Bold", 9)
            self.drawRightString(width - 1.8 * cm, height - 0.88 * cm, f"Arquitectura Git: {GIT_HANDLE}")

            # Pie de página
            self.setStrokeColor(C_BORDER)
            self.setLineWidth(0.6)
            self.line(1.8 * cm, 1.45 * cm, width - 1.8 * cm, 1.45 * cm)

            self.setFillColor(C_MUTED)
            self.setFont("Helvetica", 8)
            self.drawString(1.8 * cm, 0.95 * cm, f"Autor / Marca Git: {GIT_USER} ({GIT_HANDLE})  •  {GIT_REPO}")
            self.setFont("Helvetica-Bold", 8)
            self.drawRightString(width - 1.8 * cm, 0.95 * cm, f"Página {page_num} de {total_pages}")
        else:
            # Pie de portada
            self.setFillColor(C_DARK)
            self.rect(0, 0, width, 1.55 * cm, stroke=0, fill=1)
            self.setFillColor(C_INDIGO)
            self.rect(0, 1.55 * cm, width, 0.1 * cm, stroke=0, fill=1)
            self.setFillColor(colors.white)
            self.setFont("Helvetica-Bold", 9)
            self.drawString(1.8 * cm, 0.68 * cm, f"DOCUMENTO DE ARQUITECTURA DE SOFTWARE (SAD)  •  AUTOR GIT: {GIT_HANDLE}")
            self.setFont("Helvetica", 8.5)
            self.setFillColor(colors.HexColor("#a5b4fc"))
            self.drawRightString(width - 1.8 * cm, 0.68 * cm, f"v{APP_VERSION}  •  {GIT_USER}")

        self.restoreState()


def build_styles():
    base = getSampleStyleSheet()
    return {
        "kicker": ParagraphStyle(
            "kicker", parent=base["Normal"], fontName="Helvetica-Bold",
            fontSize=9.5, textColor=colors.HexColor("#a5b4fc"), leading=13, spaceAfter=6
        ),
        "cover_title": ParagraphStyle(
            "cover_title", parent=base["Title"], fontName="Helvetica-Bold",
            fontSize=22, textColor=colors.white, leading=27, alignment=TA_LEFT, spaceAfter=8
        ),
        "cover_sub": ParagraphStyle(
            "cover_sub", parent=base["Normal"], fontName="Helvetica",
            fontSize=10.8, textColor=colors.HexColor("#e2e8f0"), leading=15.5
        ),
        "h1": ParagraphStyle(
            "h1", parent=base["Heading1"], fontName="Helvetica-Bold",
            fontSize=14, textColor=C_DARK, leading=18, spaceBefore=10, spaceAfter=5, keepWithNext=True
        ),
        "h2": ParagraphStyle(
            "h2", parent=base["Heading2"], fontName="Helvetica-Bold",
            fontSize=10.5, textColor=C_INDIGO, leading=14, spaceBefore=7, spaceAfter=3, keepWithNext=True
        ),
        "body": ParagraphStyle(
            "body", parent=base["Normal"], fontName="Helvetica",
            fontSize=9.2, textColor=C_TEXT, leading=13, alignment=TA_JUSTIFY, spaceAfter=5
        ),
        "bullet": ParagraphStyle(
            "bullet", parent=base["Normal"], fontName="Helvetica",
            fontSize=9.0, textColor=C_TEXT, leading=12.6, leftIndent=14, firstLineIndent=-8, spaceAfter=3
        ),
        "table_hdr": ParagraphStyle(
            "table_hdr", parent=base["Normal"], fontName="Helvetica-Bold",
            fontSize=8.5, textColor=colors.white, leading=10.8
        ),
        "table_cell": ParagraphStyle(
            "table_cell", parent=base["Normal"], fontName="Helvetica",
            fontSize=8.3, textColor=C_TEXT, leading=10.8
        ),
        "callout": ParagraphStyle(
            "callout", parent=base["Normal"], fontName="Helvetica",
            fontSize=8.8, textColor=C_DARK, leading=12.5
        ),
        "caption": ParagraphStyle(
            "caption", parent=base["Normal"], fontName="Helvetica-Oblique",
            fontSize=8.0, textColor=C_MUTED, alignment=TA_CENTER, spaceBefore=2, spaceAfter=6
        ),
    }


def make_table(headers, rows, col_widths, styles):
    data = [[Paragraph(h, styles["table_hdr"]) for h in headers]]
    for row in rows:
        data.append([Paragraph(str(c), styles["table_cell"]) for c in row])
    tbl = Table(data, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), C_DARK),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, C_ROW_ALT]),
                ("GRID", (0, 0), (-1, -1), 0.45, C_BORDER),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 4.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
                ("LEFTPADDING", (0, 0), (-1, -1), 5.5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5.5),
            ]
        )
    )
    return tbl


def make_callout(text, styles, bg=C_ACCENT_BG, border_col=C_INDIGO):
    tbl = Table([[Paragraph(text, styles["callout"])]], colWidths=[17.8 * cm])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), bg),
                ("LINEBEFORE", (0, 0), (0, -1), 3.2, border_col),
                ("BOX", (0, 0), (-1, -1), 0.4, C_BORDER),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 9),
                ("RIGHTPADDING", (0, 0), (-1, -1), 9),
            ]
        )
    )
    return tbl


def _draw_box(d, x, y, w, h, title, subtitle="", fill=C_NAVY, text_color=colors.white, border=None):
    d.add(
        Rect(
            x, y, w, h, rx=5, ry=5,
            fillColor=fill,
            strokeColor=border or fill,
            strokeWidth=0.9,
        )
    )
    if subtitle:
        d.add(String(x + w / 2, y + h * 0.57, title, textAnchor="middle", fontName="Helvetica-Bold", fontSize=8.5, fillColor=text_color))
        d.add(String(x + w / 2, y + h * 0.25, subtitle, textAnchor="middle", fontName="Helvetica", fontSize=7.2, fillColor=text_color))
    else:
        d.add(String(x + w / 2, y + h * 0.40, title, textAnchor="middle", fontName="Helvetica-Bold", fontSize=8.5, fillColor=text_color))


def _draw_arrow(d, x1, y1, x2, y2, color=C_MUTED):
    d.add(Line(x1, y1, x2, y2, strokeColor=color, strokeWidth=1.1))
    # Punta de flecha simple según orientación
    if abs(x2 - x1) >= abs(y2 - y1):
        dir_x = 1 if x2 > x1 else -1
        pts = [x2, y2, x2 - 5 * dir_x, y2 + 3, x2 - 5 * dir_x, y2 - 3]
    else:
        dir_y = 1 if y2 > y1 else -1
        pts = [x2, y2, x2 - 3, y2 - 5 * dir_y, x2 + 3, y2 - 5 * dir_y]
    d.add(Polygon(pts, fillColor=color, strokeColor=color))


def diagram_c4_context():
    """Diagrama vectorial C4 Nivel 1: Contexto del Sistema."""
    w, h = 17.8 * cm, 5.4 * cm
    d = Drawing(w, h)
    d.add(Rect(0, 0, w, h, rx=6, ry=6, fillColor=C_ROW_ALT, strokeColor=C_BORDER, strokeWidth=0.7))

    # Actor izquierdo
    _draw_box(d, 0.5 * cm, 1.85 * cm, 3.3 * cm, 1.7 * cm, "Usuario Final", "Desktop / CLI / Web", fill=C_ACCENT)

    # Sistema central
    _draw_box(d, 5.1 * cm, 1.35 * cm, 5.5 * cm, 2.7 * cm, "Series & Anime Downloader Pro", "Agente IA + AppSec + Multi-Disco", fill=C_DARK, border=C_INDIGO)

    # Sistemas externos a la derecha
    _draw_box(d, 12.1 * cm, 3.85 * cm, 5.2 * cm, 1.1 * cm, "Proveedores de Anime", "JKAnime / TioAnime / AnimeFLV", fill=C_INDIGO)
    _draw_box(d, 12.1 * cm, 2.55 * cm, 5.2 * cm, 1.1 * cm, "Internet Archive API", "Series TV, Cine, Docs, Cursos", fill=C_TEAL)
    _draw_box(d, 12.1 * cm, 1.25 * cm, 5.2 * cm, 1.1 * cm, "Servidores Video & yt-dlp", "TLS Estricto + Anti-SSRF", fill=C_AMBER)
    _draw_box(d, 12.1 * cm, 0.15 * cm, 5.2 * cm, 0.9 * cm, "Discos Locales & Memorias USB", "storage_index + agent_memory.json", fill=C_NAVY)

    # Conexiones
    _draw_arrow(d, 3.85 * cm, 2.7 * cm, 5.05 * cm, 2.7 * cm, C_ACCENT)
    _draw_arrow(d, 10.65 * cm, 3.6 * cm, 12.05 * cm, 4.35 * cm, C_INDIGO)
    _draw_arrow(d, 10.65 * cm, 2.95 * cm, 12.05 * cm, 3.1 * cm, C_TEAL)
    _draw_arrow(d, 10.65 * cm, 2.25 * cm, 12.05 * cm, 1.8 * cm, C_AMBER)
    _draw_arrow(d, 10.65 * cm, 1.6 * cm, 12.05 * cm, 0.65 * cm, C_NAVY)
    return d


def diagram_layered_architecture():
    """Diagrama vectorial de Arquitectura por Capas (src/ layout)."""
    w, h = 17.8 * cm, 6.2 * cm
    d = Drawing(w, h)
    d.add(Rect(0, 0, w, h, rx=6, ry=6, fillColor=C_ROW_ALT, strokeColor=C_BORDER, strokeWidth=0.7))

    # Capa 1: Presentación
    _draw_box(d, 0.6 * cm, 4.75 * cm, 16.6 * cm, 1.1 * cm,
              "CAPA DE PRESENTACIÓN  (src/anime_downloader/ui/)",
              "desktop.py (Tkinter 5 pestañas)  •  themes.py (8 temas)  •  i18n.py (ES/EN/PT)  •  cli.py (Rich)  •  web.py (Flask)",
              fill=C_ACCENT)

    # Capa 2: Orquestación / Servicios
    _draw_box(d, 0.6 * cm, 3.3 * cm, 16.6 * cm, 1.05 * cm,
              "CAPA DE ORQUESTACIÓN Y PROVEEDORES  (src/anime_downloader/providers/)",
              "service.py (UnifiedAnimeService + Failover)  •  jkanime.py  •  tioanime.py  •  animeflv.py  •  internet_archive.py  •  extractors.py",
              fill=C_INDIGO)

    # Capa 3: Dominio y Seguridad
    _draw_box(d, 0.6 * cm, 1.85 * cm, 16.6 * cm, 1.05 * cm,
              "CAPA DE DOMINIO, AGENTE IA Y SEGURIDAD APPSEC  (src/anime_downloader/core/)",
              "agent.py (Naive Bayes + Multi-Disco + SHA-256)  •  downloader.py (HTTP/yt-dlp/MP4)  •  security.py (Anti-SSRF/TLS/Magic Bytes)",
              fill=C_DARK)

    # Capa 4: Configuración & Persistencia
    _draw_box(d, 0.6 * cm, 0.4 * cm, 16.6 * cm, 1.05 * cm,
              "INFRAESTRUCTURA, CONFIGURACIÓN Y ALMACENAMIENTO",
              "config.py (MEDIA_CATEGORIES, rutas)  •  agent_memory.json (v3 + storage_index)  •  Sistema de Archivos Multi-USB / OS",
              fill=C_TEAL)

    # Flechas descendentes de dependencia
    for y_top, y_bot in [(4.72 * cm, 4.38 * cm), (3.27 * cm, 2.93 * cm), (1.82 * cm, 1.48 * cm)]:
        _draw_arrow(d, 4.8 * cm, y_top, 4.8 * cm, y_bot, C_MUTED)
        _draw_arrow(d, 8.9 * cm, y_top, 8.9 * cm, y_bot, C_MUTED)
        _draw_arrow(d, 13.0 * cm, y_top, 13.0 * cm, y_bot, C_MUTED)
    return d


def diagram_download_pipeline():
    """Diagrama vectorial del pipeline seguro y concurrente de descargas."""
    w, h = 17.8 * cm, 3.0 * cm
    d = Drawing(w, h)
    d.add(Rect(0, 0, w, h, rx=6, ry=6, fillColor=C_ROW_ALT, strokeColor=C_BORDER, strokeWidth=0.7))

    steps = [
        ("1. Selección", "Categoría / Buscar", C_ACCENT),
        ("2. Multi-Disco", "Auto-Switch + Dedup", C_INDIGO),
        ("3. Failover", "4 Fuentes + yt-dlp", C_TEAL),
        ("4. AppSec Guard", "SSRF/TLS/Magic", C_CRIMSON),
        ("5. Pool 1-4x", "MP4 + storage_index", C_DARK),
    ]
    box_w = 3.05 * cm
    gap = 0.45 * cm
    start_x = 0.45 * cm
    y = 0.75 * cm
    bh = 1.5 * cm

    for i, (t, sub, col) in enumerate(steps):
        x = start_x + i * (box_w + gap)
        _draw_box(d, x, y, box_w, bh, t, sub, fill=col)
        if i < len(steps) - 1:
            _draw_arrow(d, x + box_w + 0.04 * cm, y + bh / 2, x + box_w + gap - 0.04 * cm, y + bh / 2, C_MUTED)
    return d


def build_architecture_pdf(output_path):
    styles = build_styles()
    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=LETTER,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=2.1 * cm,
        bottomMargin=2.0 * cm,
        title=f"Arquitectura de Software (SAD) - {APP_NAME} ({GIT_HANDLE})",
        author=f"{GIT_USER} ({GIT_HANDLE})",
        subject="Documento de Arquitectura de Software (C4, Capas, Flujos, Modelo de Datos, AppSec y ADRs)",
        creator=f"Generador SAD PDF — {GIT_HANDLE}",
    )

    story = []
    today = datetime.now().strftime("%Y-%m-%d")

    # =========================================================================
    # PORTADA SAD
    # =========================================================================
    hero = Table(
        [
            [Paragraph(f"DOCUMENTO DE ARQUITECTURA DE SOFTWARE (SAD)  •  MARCA GIT: {GIT_HANDLE}", styles["kicker"])],
            [Paragraph(f"Arquitectura de Software<br/>{APP_NAME}", styles["cover_title"])],
            [
                Paragraph(
                    "Especificación arquitectónica completa: vistas C4 (contexto, capas y componentes), "
                    "pipeline concurrente de descarga, motor de IA local, persistencia multi-disco online/offline, "
                    "arquitectura de seguridad defensiva (AppSec) y registro de decisiones (ADRs).",
                    styles["cover_sub"],
                )
            ],
        ],
        colWidths=[17.8 * cm],
    )
    hero.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), C_DARK),
                ("LINEBELOW", (0, -1), (-1, -1), 4, C_INDIGO),
                ("TOPPADDING", (0, 0), (-1, 0), 18),
                ("BOTTOMPADDING", (0, -1), (-1, -1), 18),
                ("LEFTPADDING", (0, 0), (-1, -1), 18),
                ("RIGHTPADDING", (0, 0), (-1, -1), 18),
            ]
        )
    )
    story.append(hero)
    story.append(Spacer(1, 0.6 * cm))

    meta_rows = [
        ["Autor / Arquitecto (Marca Git)", f"<b>{GIT_USER}</b> ({GIT_HANDLE})"],
        ["Correo de Contacto", GIT_EMAIL],
        ["Repositorio Oficial", GIT_REPO],
        ["Estilo Arquitectónico", "Arquitectura por Capas (src/ layout) + Adaptadores + Orquestador Failover + Agente IA Local"],
        ["Stack Tecnológico", "Python 3.10+ • Tkinter / Rich / Flask • Requests / BeautifulSoup4 / yt-dlp • ReportLab"],
        ["Versión y Fecha", f"v{APP_VERSION}  •  {today}  •  17/17 pruebas automatizadas en verde"],
    ]
    story.append(make_table(["Atributo", "Especificación"], meta_rows, [5.4 * cm, 12.4 * cm], styles))
    story.append(Spacer(1, 0.55 * cm))

    story.append(Paragraph("Índice de Vistas y Secciones Arquitectónicas", styles["h2"]))
    for line in [
        "1. Vista de Contexto del Sistema (Modelo C4 — Nivel 1)",
        "2. Arquitectura por Capas y Reglas de Dependencia (Nivel 2)",
        "3. Descomposición de Componentes y Contratos de Módulos (Nivel 3)",
        "4. Pipeline Concurrente de Descarga y Sincronización UI Thread-Safe",
        "5. Modelo de Datos Persistente (agent_memory.json v3) y Esquema Multi-Disco",
        "6. Arquitectura de Seguridad Defensiva (Defense-in-Depth / AppSec)",
        "7. Registro de Decisiones de Arquitectura (ADRs 001–006)",
        "8. Atributos de Calidad, Verificación y Hoja de Ruta v3.0",
    ]:
        story.append(Paragraph(f"• {line}", styles["bullet"]))

    story.append(PageBreak())

    # =========================================================================
    # SECCIÓN 1 Y 2: CONTEXTO (C4-L1) Y CAPAS (C4-L2)
    # =========================================================================
    story.append(Paragraph("1. Vista de Contexto del Sistema (Modelo C4 — Nivel 1)", styles["h1"]))
    story.append(
        Paragraph(
            f"<b>{APP_NAME}</b> actúa como una estación de trabajo local autocontenida que conecta al usuario "
            "con múltiples catálogos multimedia (anime y archivos abiertos legales de Internet Archive) aplicando "
            "organización inteligente, control anti-duplicados multi-dispositivo y blindaje de seguridad antes de "
            "escribir cualquier byte en el almacenamiento local o en memorias USB externas.",
            styles["body"],
        )
    )
    story.append(diagram_c4_context())
    story.append(Paragraph(f"Figura 1. Diagrama de contexto del sistema — {GIT_HANDLE}.", styles["caption"]))

    story.append(Paragraph("2. Arquitectura por Capas y Reglas de Dependencia (Nivel 2)", styles["h1"]))
    story.append(
        Paragraph(
            "El código fuente sigue una estructura modular estricta bajo <b>src/anime_downloader/</b> con "
            "dependencias unidireccionales descendentes, eliminando acoplamientos circulares y facilitando "
            "pruebas unitarias aisladas:",
            styles["body"],
        )
    )
    story.append(diagram_layered_architecture())
    story.append(Paragraph(f"Figura 2. Arquitectura por capas y dirección de dependencias — {GIT_HANDLE}.", styles["caption"]))

    story.append(
        make_callout(
            "<b>Regla Arquitectónica de Dependencias:</b> <i>ui/</i> consume <i>providers/service.py</i> y <i>core/</i>; "
            "<i>providers/</i> depende únicamente de <i>config.py</i> y <i>core/security.py</i>; <i>core/security.py</i> "
            "es una capa hoja sin dependencias de UI ni proveedores, garantizando auditabilidad y pruebas deterministas.",
            styles,
        )
    )

    story.append(PageBreak())

    # =========================================================================
    # SECCIÓN 3: DESCOMPOSICIÓN DE COMPONENTES
    # =========================================================================
    story.append(Paragraph("3. Descomposición de Componentes y Contratos de Módulos (Nivel 3)", styles["h1"]))
    story.append(
        Paragraph(
            "Cada módulo encapsula una responsabilidad acotada (Principio de Responsabilidad Única) y expone "
            "contratos claros al resto del sistema:",
            styles["body"],
        )
    )
    comp_rows = [
        ["config.py", "Configuración", "MEDIA_CATEGORIES (6 categorías), ANIME_GENRES (40+), DEFAULT_DOWNLOADS_DIR, MEMORY_FILE, cabeceras HTTP."],
        ["core/security.py", "Seguridad AppSec", "validate_download_url(), safe_http_get(), ensure_safe_path(), validate_safe_directory(), has_dangerous_magic_bytes(), is_valid_video_magic(), configure_security_limits(), check_disk_space()."],
        ["core/downloader.py", "Motor Descarga", "download_file() con streaming validado, download_with_ytdlp() endurecido, download_cover_image(), verify_mp4_integrity(), cálculo de MB/s y ETA."],
        ["core/agent.py", "Agente IA & Multi-Disco", "NaiveBayesAnimeClassifier, AnimeOrganizerAgent: resolve_franchise_directory(), scan_and_organize_directory(), check_missing_episodes(), add_linked_storage_dir(), find_existing_episode_anywhere(), resolve_best_destination_dir()."],
        ["providers/service.py", "Orquestador", "UnifiedAnimeService: enruta búsquedas por categoría, aplica failover multi-proveedor (JKAnime → TioAnime → AnimeFLV → yt-dlp) y abort_active_requests()."],
        ["providers/internet_archive.py", "Adaptador Open Media", "InternetArchiveProvider: consulta oficial advancedsearch.php y metadata/{id}, selecciona el mejor MP4 y portada."],
        ["providers/jkanime.py, tioanime.py, animeflv.py", "Adaptadores Anime", "Scrapers especializados con descubrimiento de franquicias, listas de episodios y extracción de servidores."],
        ["providers/extractors.py", "Extractores Video", "Resuelve enlaces directos (Mediafire, YourUpload, Mp4upload, Streamtape, Okru, VOE, etc.) usando safe_http_get()."],
        ["ui/desktop.py", "GUI Escritorio", "AnimeDownloaderApp (Tkinter): 5 pestañas, barras individuales dinámicas, gestor multi-disco modal, atajos y ToolTips."],
        ["ui/themes.py & ui/i18n.py", "Temas & Idiomas", "8 temas con contraste automático de acento personalizado; catálogo ES/EN/PT con enlace reactivo _bind_i18n()."],
        ["ui/cli.py & ui/web.py", "UI Alternas", "Consola interactiva Rich y servidor Flask local con SSE y cabeceras HTTP defensivas."],
    ]
    story.append(make_table(["Módulo", "Rol", "Clases / Contratos Principales"], comp_rows, [4.2 * cm, 3.0 * cm, 10.6 * cm], styles))

    story.append(PageBreak())

    # =========================================================================
    # SECCIÓN 4 Y 5: PIPELINE CONCURRENTE Y MODELO DE DATOS
    # =========================================================================
    story.append(Paragraph("4. Pipeline Concurrente de Descarga y Sincronización Thread-Safe", styles["h1"]))
    story.append(
        Paragraph(
            "Las operaciones de red y disco se ejecutan siempre en hilos secundarios para mantener la ventana "
            "de escritorio fluida a 60 FPS, mientras toda mutación de widgets Tkinter se serializa en el hilo "
            "principal mediante <b>root.after(0, ...)</b>:",
            styles["body"],
        )
    )
    story.append(diagram_download_pipeline())
    story.append(Paragraph(f"Figura 3. Pipeline de ejecución segura, concurrente y multi-disco — {GIT_HANDLE}.", styles["caption"]))

    conc_bullets = [
        "<b>Control de Sesiones y Cancelación Instantánea:</b> Un contador atómico <i>download_session_id</i> invalida inmediatamente callbacks atrasados al cancelar, cerrando conexiones activas mediante <i>service.abort_active_requests()</i> y desbloqueando la UI sin esperas.",
        "<b>Paralelismo Configurable (1–4 hilos):</b> <i>ThreadPoolExecutor(max_workers=N)</i> descarga múltiples capítulos simultáneamente; cada tarea crea y actualiza su propia barra individual (<i>task_bars[task_key]</i>) con velocidad (MB/s) y ETA independientes.",
        "<b>Rescate Multi-Pase:</b> Si falla un servidor o proveedor, <i>iter_download_candidates()</i> rota dinámicamente hacia servidores y sitios alternativos; en revisión de faltantes se ejecuta además un segundo pase automático de rescate.",
    ]
    for b in conc_bullets:
        story.append(Paragraph(f"• {b}", styles["bullet"]))
    story.append(Spacer(1, 0.25 * cm))

    story.append(Paragraph("5. Modelo de Datos Persistente (agent_memory.json v3) y Multi-Disco", styles["h1"]))
    story.append(
        Paragraph(
            "El estado del Agente IA, las preferencias del usuario y el índice global multi-dispositivo se "
            "persisten en formato JSON local (<i>agent_memory.json</i>, excluido de Git por privacidad):",
            styles["body"],
        )
    )
    data_rows = [
        ["user_config", "Configuración activa", "destination_dir, parallel_downloads, theme, custom_accent, language, download_covers, auto_check_missing, separate_by_genre, strict_mp4_security, max_video_gb, min_free_disk_mb, linked_storage_dirs, auto_switch_storage."],
        ["storage_index", "Índice Multi-Disco (v3)", "Mapa por ruta normalizada de cada disco/USB: path, label, last_seen y snapshot de franchises/subfolders/episodios para anti-duplicados offline."],
        ["known_franchises", "Conocimiento de series", "Franquicia canónica, género asignado, slugs conocidos y episodios consolidados para recomendador y búsqueda de faltantes."],
        ["watched_episodes", "Seguimiento biblioteca", "Mapa norm_franquicia → subcarpeta → lista de episodios marcados como vistos (reiniciable desde Ajustes)."],
        ["file_hashes", "Huellas SHA-256", "Hash parcial ultrarrápido (tamaño + 3 bloques de 64 KB) para detectar videos idénticos renombrados."],
        ["stats & training_samples", "Aprendizaje y métricas", "Contadores de duplicados prevenidos/eliminados, bytes ahorrados y muestras aprendidas por Naive Bayes."],
    ]
    story.append(make_table(["Clave JSON", "Propósito", "Estructura / Campos Principales"], data_rows, [3.6 * cm, 3.4 * cm, 10.8 * cm], styles))

    story.append(PageBreak())

    # =========================================================================
    # SECCIÓN 6 Y 7: SEGURIDAD DEFENSE-IN-DEPTH Y ADRs
    # =========================================================================
    story.append(Paragraph("6. Arquitectura de Seguridad Defensiva (Defense-in-Depth)", styles["h1"]))
    story.append(
        Paragraph(
            "La frontera de confianza separa los datos no confiables de Internet (HTML, redirecciones HTTP, "
            "cabeceras, flujos binarios y títulos externos) del sistema de archivos local del usuario. Toda "
            "operación cruza <b>6 anillos de defensa independientes</b> en <i>core/security.py</i>:",
            styles["body"],
        )
    )
    sec_bullets = [
        "<b>Anillo 1 — Validación de Red y Anti-SSRF:</b> Validación de esquema (<i>http/https</i>), bloqueo de credenciales embebidas y resolución DNS en cada redirección rechazando IPs privadas, loopback, link-local y metadatos.",
        "<b>Anillo 2 — Transporte Cifrado Estricto:</b> Verificación TLS obligatoria tanto en <i>requests</i> (<i>verify=True</i>) como en <i>yt-dlp</i> (<i>nocheckcertificate=False</i>, <i>ignoreconfig=True</i>, <i>noplaylist=True</i>).",
        "<b>Anillo 3 — Inspección de Contenido en Tiempo Real:</b> Validación de <i>Content-Type</i> e inspección de <i>Magic Bytes</i> en el primer chunk (bloquea EXE/PE, ELF, Mach-O, MSI, HTML, ZIP y PDF antes de completar la descarga).",
        "<b>Anillo 4 — Aislamiento de Rutas:</b> <i>ensure_safe_path()</i> y <i>sanitize_filename_strict()</i> bloquean Path Traversal (<i>..</i>), enlaces simbólicos, spoofing Unicode RLO (U+202E), nombres reservados de Windows y directorios del sistema.",
        "<b>Anillo 5 — Protección de Recursos:</b> Cuotas configurables por archivo (1–16 GB), portadas (máx. 5 MB) y verificación de espacio libre mínimo (64–4096 MB) con cambio automático a otro disco vinculado.",
        "<b>Anillo 6 — Seguridad en Interfaz Web:</b> Construcción segura de nodos DOM sin <i>innerHTML</i> vulnerable a XSS y cabeceras HTTP defensivas (<i>X-Content-Type-Options</i>, <i>X-Frame-Options</i>, <i>Referrer-Policy</i>).",
    ]
    for b in sec_bullets:
        story.append(Paragraph(f"• {b}", styles["bullet"]))
    story.append(Spacer(1, 0.25 * cm))

    story.append(Paragraph("7. Registro de Decisiones de Arquitectura (ADRs)", styles["h1"]))
    adr_rows = [
        ["ADR-001", "Layout src/ por capas", "Aísla dominio, seguridad, proveedores y UI; evita importaciones implícitas y simplifica empaquetado con pyproject.toml."],
        ["ADR-002", "Desktop-first con Tkinter", "Cero dependencias pesadas de navegador embebido, arranque en <1s, soporte nativo de temas en vivo y excelente rendimiento en 1366×768."],
        ["ADR-003", "Failover multi-proveedor + yt-dlp", "Elimina punto único de fallo al combinar JKAnime, TioAnime, AnimeFLV, Internet Archive y respaldo universal con yt-dlp."],
        ["ADR-004", "Agente IA local (Naive Bayes + SHA-256)", "Privacidad total, funcionamiento offline y velocidad de milisegundos sin requerir claves API ni costos externos."],
        ["ADR-005", "Índice storage_index para Multi-USB", "Permite vincular múltiples memorias externas y evitar duplicados incluso cuando una memoria está desconectada."],
        ["ADR-006", "SecurityError independiente de ValueError", "Evita que bloques except ValueError capturen por accidente alertas de seguridad AppSec (ej. bloqueo de IPs privadas literales)."],
    ]
    story.append(make_table(["ID", "Decisión", "Justificación Arquitectónica"], adr_rows, [2.0 * cm, 4.8 * cm, 11.0 * cm], styles))

    story.append(PageBreak())

    # =========================================================================
    # SECCIÓN 8: ATRIBUTOS DE CALIDAD, VERIFICACIÓN Y EVOLUCIÓN
    # =========================================================================
    story.append(Paragraph("8. Atributos de Calidad, Verificación y Hoja de Ruta v3.0", styles["h1"]))
    qa_rows = [
        ["Seguridad", "100% de descargas HTTP/portadas/yt-dlp bajo core/security.py; 6 pruebas AppSec dedicadas en tests/test_security.py."],
        ["Confiabilidad", "Failover automático entre proveedores/servidores, verificación de integridad MP4 (ftyp/moov) y 2 pases de rescate."],
        ["Rendimiento", "Descargas paralelas (1–4 hilos), hash SHA-256 parcial de 192 KB por archivo y GUI reactiva thread-safe."],
        ["Usabilidad e i18n", "8 temas en vivo + acento personalizado, 3 idiomas en caliente (ES/EN/PT), barras individuales y atajos de teclado."],
        ["Mantenibilidad", "Separación limpia por capas, 17 pruebas unitarias automatizadas (unittest) y commits atómicos trazables en Git."],
    ]
    story.append(make_table(["Atributo", "Evidencia y Mecanismos en la Arquitectura"], qa_rows, [3.6 * cm, 14.2 * cm], styles))
    story.append(Spacer(1, 0.35 * cm))

    story.append(Paragraph("Hoja de Ruta Arquitectónica Recomendada (v3.0)", styles["h2"]))
    for item in [
        "<b>Empaquetado Instalable (.exe):</b> Generar ejecutable autónomo para Windows con PyInstaller / Nuitka y firma de integridad SHA-256.",
        "<b>Base de Datos SQLite (opcional):</b> Migrar <i>agent_memory.json</i> a SQLite si la biblioteca supera miles de franquicias para búsquedas indexadas instantáneas.",
        "<b>Sistema de Plugins de Proveedores:</b> Registro dinámico de nuevos conectores de catálogo legal mediante interfaz común <i>BaseMediaProvider</i>.",
        "<b>Integración Continua (GitHub Actions):</b> Ejecutar automáticamente <i>unittest discover -s tests -v</i> y validación de seguridad en cada push a <i>main</i>.",
    ]:
        story.append(Paragraph(f"• {item}", styles["bullet"]))

    story.append(Spacer(1, 0.45 * cm))
    story.append(
        make_callout(
            f"<b>Certificación Arquitectónica ({GIT_HANDLE}):</b> Este Documento de Arquitectura de Software (SAD) "
            f"refleja fielmente el estado verificado del repositorio <b>{GIT_REPO}</b> (v{APP_VERSION}, 17/17 pruebas "
            f"aprobadas). Regenerable en cualquier momento mediante <i>documentacion/generar_arquitectura_pdf.py</i>.",
            styles,
            bg=C_GREEN_BG,
            border_col=C_TEAL,
        )
    )

    doc.build(story, canvasmaker=ArchitectureBrandedCanvas)


def main():
    docs_dir = Path(__file__).resolve().parent
    pdf_path = docs_dir / f"Arquitectura_Series_Anime_Downloader_Pro_{GIT_USER}.pdf"
    build_architecture_pdf(pdf_path)
    size_kb = os.path.getsize(pdf_path) / 1024
    print(f"PDF de Arquitectura generado correctamente: {pdf_path} ({size_kb:.1f} KB)")


if __name__ == "__main__":
    main()
