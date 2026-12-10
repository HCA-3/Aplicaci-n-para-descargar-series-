#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Generador oficial de la documentación en PDF de Series & Anime Downloader Pro
con marca de agua y firma de usuario Git: @HCA-3.
"""

import os
from datetime import datetime
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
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

# Metadatos de marca del autor Git
GIT_USER = "HCA-3"
GIT_HANDLE = "@HCA-3"
GIT_EMAIL = "dscastelblanco82@ucatolica.edu.co"
GIT_REPO = "https://github.com/HCA-3/Aplicaci-n-para-descargar-series-.git"
APP_NAME = "Series & Anime Downloader Pro"
APP_VERSION = "2.0.0"

# Paleta corporativa inspirada en Catppuccin Mocha / Modern Tech
C_DARK = colors.HexColor("#1e1e2e")
C_NAVY = colors.HexColor("#181825")
C_ACCENT = colors.HexColor("#2563eb")
C_ACCENT_LIGHT = colors.HexColor("#dbeafe")
C_SUCCESS = colors.HexColor("#15803d")
C_SUCCESS_BG = colors.HexColor("#dcfce7")
C_TEXT = colors.HexColor("#1f2937")
C_MUTED = colors.HexColor("#6b7280")
C_BORDER = colors.HexColor("#cbd5e1")
C_ROW_ALT = colors.HexColor("#f8fafc")
C_WATERMARK = colors.HexColor("#e2e8f0")


class NumberedBrandedCanvas(canvas.Canvas):
    """Canvas personalizado que dibuja marca de agua Git (@HCA-3), cabecera y pie en cada página."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_page_chrome(num_pages)
            super().showPage()
        super().save()

    def _draw_page_chrome(self, page_count):
        page_num = self._pageNumber
        width, height = LETTER

        self.saveState()

        # 1. Marca de agua diagonal translúcida con el usuario de Git (nunca tapa el texto)
        if page_num > 1:
            self.saveState()
            self.translate(width / 2.0, height / 2.0)
            self.rotate(36)
            self.setFillColor(C_ACCENT)
            if hasattr(self, "setFillAlpha"):
                self.setFillAlpha(0.075)
            self.setFont("Helvetica-Bold", 48)
            self.drawCentredString(0, 14, f"{GIT_HANDLE}  •  {GIT_USER}")
            self.setFont("Helvetica-Bold", 14)
            self.drawCentredString(0, -14, "github.com/HCA-3  |  Documentación Oficial")
            self.restoreState()

            # 2. Encabezado superior con marca Git
            self.setFillColor(C_DARK)
            self.rect(0, height - 1.35 * cm, width, 1.35 * cm, stroke=0, fill=1)
            self.setFillColor(C_ACCENT)
            self.rect(0, height - 1.43 * cm, width, 0.08 * cm, stroke=0, fill=1)

            self.setFillColor(colors.white)
            self.setFont("Helvetica-Bold", 9)
            self.drawString(1.8 * cm, height - 0.88 * cm, f"{APP_NAME}  |  Documentación Técnica v{APP_VERSION}")

            self.setFillColor(colors.HexColor("#93c5fd"))
            self.setFont("Helvetica-Bold", 9)
            self.drawRightString(width - 1.8 * cm, height - 0.88 * cm, f"Git: {GIT_HANDLE}")

            # 3. Pie de página con repositorio y numeración
            self.setStrokeColor(C_BORDER)
            self.setLineWidth(0.6)
            self.line(1.8 * cm, 1.45 * cm, width - 1.8 * cm, 1.45 * cm)

            self.setFillColor(C_MUTED)
            self.setFont("Helvetica", 8)
            self.drawString(1.8 * cm, 0.95 * cm, f"Autor / Marca Git: {GIT_USER} ({GIT_HANDLE})  •  {GIT_REPO}")
            self.setFont("Helvetica-Bold", 8)
            self.drawRightString(width - 1.8 * cm, 0.95 * cm, f"Página {page_num} de {page_count}")
        else:
            # Portada: franja decorativa inferior con firma Git
            self.setFillColor(C_NAVY)
            self.rect(0, 0, width, 1.55 * cm, stroke=0, fill=1)
            self.setFillColor(C_ACCENT)
            self.rect(0, 1.55 * cm, width, 0.1 * cm, stroke=0, fill=1)
            self.setFillColor(colors.white)
            self.setFont("Helvetica-Bold", 9)
            self.drawString(1.8 * cm, 0.68 * cm, f"PROPIEDAD Y MARCA DE AUTOR GIT: {GIT_HANDLE} ({GIT_USER})")
            self.setFont("Helvetica", 8.5)
            self.setFillColor(colors.HexColor("#93c5fd"))
            self.drawRightString(width - 1.8 * cm, 0.68 * cm, f"v{APP_VERSION}  •  Documentación Oficial")

        self.restoreState()


def build_styles():
    base = getSampleStyleSheet()
    styles = {
        "cover_kicker": ParagraphStyle(
            "cover_kicker",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=10,
            textColor=colors.HexColor("#93c5fd"),
            leading=14,
            spaceAfter=6,
        ),
        "cover_title": ParagraphStyle(
            "cover_title",
            parent=base["Title"],
            fontName="Helvetica-Bold",
            fontSize=24,
            textColor=colors.white,
            leading=29,
            alignment=TA_LEFT,
            spaceAfter=8,
        ),
        "cover_sub": ParagraphStyle(
            "cover_sub",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=11.5,
            textColor=colors.HexColor("#e2e8f0"),
            leading=16,
        ),
        "h1": ParagraphStyle(
            "h1",
            parent=base["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=14.5,
            textColor=C_DARK,
            leading=19,
            spaceBefore=12,
            spaceAfter=6,
            keepWithNext=True,
        ),
        "h2": ParagraphStyle(
            "h2",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=11,
            textColor=C_ACCENT,
            leading=15,
            spaceBefore=8,
            spaceAfter=4,
            keepWithNext=True,
        ),
        "body": ParagraphStyle(
            "body",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.5,
            textColor=C_TEXT,
            leading=13.5,
            alignment=TA_JUSTIFY,
            spaceAfter=5,
        ),
        "bullet": ParagraphStyle(
            "bullet",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.3,
            textColor=C_TEXT,
            leading=13,
            leftIndent=14,
            firstLineIndent=-8,
            spaceAfter=3.5,
        ),
        "code": ParagraphStyle(
            "code",
            parent=base["Code"],
            fontName="Courier",
            fontSize=8.2,
            textColor=colors.HexColor("#0f172a"),
            backColor=colors.HexColor("#f1f5f9"),
            leading=11.5,
            leftIndent=8,
            rightIndent=8,
            spaceBefore=3,
            spaceAfter=6,
        ),
        "table_hdr": ParagraphStyle(
            "table_hdr",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.8,
            textColor=colors.white,
            leading=11,
        ),
        "table_cell": ParagraphStyle(
            "table_cell",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.5,
            textColor=C_TEXT,
            leading=11.2,
        ),
        "callout": ParagraphStyle(
            "callout",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9,
            textColor=C_DARK,
            leading=12.8,
        ),
        "kpi_num": ParagraphStyle(
            "kpi_num",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=15,
            textColor=C_ACCENT,
            alignment=TA_CENTER,
            leading=18,
        ),
        "kpi_lbl": ParagraphStyle(
            "kpi_lbl",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=7.8,
            textColor=C_MUTED,
            alignment=TA_CENTER,
            leading=10,
        ),
    }
    return styles


def make_table(headers, rows, col_widths, styles):
    data = [[Paragraph(h, styles["table_hdr"]) for h in headers]]
    for row in rows:
        data.append([Paragraph(str(cell), styles["table_cell"]) for cell in row])
    tbl = Table(data, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), C_DARK),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, C_ROW_ALT]),
                ("GRID", (0, 0), (-1, -1), 0.45, C_BORDER),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return tbl


def make_callout(text, styles, bg=C_ACCENT_LIGHT, border_col=C_ACCENT):
    tbl = Table([[Paragraph(text, styles["callout"])]], colWidths=[17.8 * cm])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), bg),
                ("LINEBEFORE", (0, 0), (0, -1), 3.2, border_col),
                ("BOX", (0, 0), (-1, -1), 0.4, C_BORDER),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ]
        )
    )
    return tbl


def build_pdf(output_path):
    styles = build_styles()
    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=LETTER,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=2.1 * cm,
        bottomMargin=2.0 * cm,
        title=f"{APP_NAME} - Documentación Técnica ({GIT_HANDLE})",
        author=f"{GIT_USER} ({GIT_HANDLE})",
        subject="Documentación de arquitectura, seguridad AppSec, Agente IA y manual de usuario",
        creator=f"Generador Oficial PDF — {GIT_HANDLE}",
    )

    story = []
    fecha_actual = datetime.now().strftime("%Y-%m-%d")

    # =========================================================================
    # PORTADA CON MARCA DE USUARIO GIT (@HCA-3)
    # =========================================================================
    hero = Table(
        [
            [
                Paragraph(
                    f"DOCUMENTACIÓN TÉCNICA Y MANUAL DE USUARIO  •  MARCA GIT: {GIT_HANDLE}",
                    styles["cover_kicker"],
                )
            ],
            [Paragraph(APP_NAME, styles["cover_title"])],
            [
                Paragraph(
                    "Aplicación de escritorio multi-categoría en Python con Agente IA Organizador, "
                    "seguridad defensiva de descargas (AppSec), almacenamiento multi-disco/USB sin duplicados, "
                    "temas personalizables e internacionalización en vivo (ES / EN / PT).",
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
                ("LINEBELOW", (0, -1), (-1, -1), 4, C_ACCENT),
                ("TOPPADDING", (0, 0), (-1, 0), 18),
                ("BOTTOMPADDING", (0, -1), (-1, -1), 18),
                ("LEFTPADDING", (0, 0), (-1, -1), 18),
                ("RIGHTPADDING", (0, 0), (-1, -1), 18),
            ]
        )
    )
    story.append(hero)
    story.append(Spacer(1, 0.65 * cm))

    # Tarjeta de identidad y marca Git
    brand_rows = [
        ["Marca de Usuario Git", f"<b>{GIT_USER}</b>  ({GIT_HANDLE})"],
        ["Correo de Autor", GIT_EMAIL],
        ["Repositorio GitHub", GIT_REPO],
        ["Versión del Sistema", f"v{APP_VERSION}  (Python 3.10+ • Tkinter / Rich / Flask)"],
        ["Fecha de Generación", fecha_actual],
        ["Estado de Verificación", "17/17 pruebas unitarias y de seguridad AppSec aprobadas"],
    ]
    story.append(make_table(["Campo", "Detalle Oficial"], brand_rows, [5.2 * cm, 12.6 * cm], styles))
    story.append(Spacer(1, 0.6 * cm))

    # Tarjetas KPI resumen
    kpi_data = [
        [
            Paragraph("6", styles["kpi_num"]),
            Paragraph("4 + yt-dlp", styles["kpi_num"]),
            Paragraph("8 + Custom", styles["kpi_num"]),
            Paragraph("3", styles["kpi_num"]),
            Paragraph("17/17", styles["kpi_num"]),
        ],
        [
            Paragraph("Categorías de Contenido", styles["kpi_lbl"]),
            Paragraph("Proveedores Integrados", styles["kpi_lbl"]),
            Paragraph("Temas en Vivo", styles["kpi_lbl"]),
            Paragraph("Idiomas (ES/EN/PT)", styles["kpi_lbl"]),
            Paragraph("Tests Automatizados", styles["kpi_lbl"]),
        ],
    ]
    kpi_tbl = Table(kpi_data, colWidths=[3.56 * cm] * 5)
    kpi_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), C_ROW_ALT),
                ("BOX", (0, 0), (-1, -1), 0.7, C_BORDER),
                ("INNERGRID", (0, 0), (-1, -1), 0.4, C_BORDER),
                ("TOPPADDING", (0, 0), (-1, 0), 10),
                ("BOTTOMPADDING", (0, 1), (-1, 1), 9),
            ]
        )
    )
    story.append(kpi_tbl)
    story.append(Spacer(1, 0.6 * cm))

    # Índice de contenidos
    story.append(Paragraph("Contenido del Documento", styles["h2"]))
    toc_items = [
        "1. Visión General y Objetivos del Programa",
        "2. Arquitectura por Capas y Estructura de Carpetas",
        "3. Catálogo Multi-Categoría y Proveedores de Contenido",
        "4. Agente IA Organizador, Clasificador y Anti-Duplicados",
        "5. Almacenamiento Multi-Disco / Memorias USB (Online y Offline)",
        "6. Seguridad Defensiva de Descargas (Ingeniería AppSec)",
        "7. Interfaz de Escritorio, Temas, Ajustes e Idiomas (i18n)",
        "8. Instalación, Uso, Atajos y Pruebas Automatizadas",
    ]
    for item in toc_items:
        story.append(Paragraph(f"• {item}", styles["bullet"]))

    story.append(PageBreak())

    # =========================================================================
    # SECCIÓN 1: VISIÓN GENERAL
    # =========================================================================
    story.append(Paragraph("1. Visión General y Objetivos del Programa", styles["h1"]))
    story.append(
        Paragraph(
            f"<b>{APP_NAME}</b> es una aplicación de escritorio desarrollada en Python bajo la autoría "
            f"de <b>{GIT_HANDLE}</b>, diseñada para buscar, descargar, verificar y organizar automáticamente "
            "series, anime, películas, caricaturas clásicas, documentales y cursos educativos. Combina una "
            "interfaz gráfica moderna en <b>Tkinter</b> (con modo alterno en consola <b>Rich</b> y modo web <b>Flask</b>) "
            "con un <b>Agente de Inteligencia Artificial</b> local y controles estrictos de <b>seguridad defensiva (AppSec)</b>.",
            styles["body"],
        )
    )
    story.append(
        make_callout(
            f"<b>Principios de Diseño ({GIT_HANDLE}):</b> (1) Experiencia desktop ágil con barras de progreso "
            "individuales y cancelación instantánea; (2) Cero archivos repetidos incluso repartidos en varias "
            "memorias USB o discos externos; (3) Seguridad por defecto contra malware, SSRF y corrupción de video.",
            styles,
        )
    )
    story.append(Spacer(1, 0.3 * cm))

    # =========================================================================
    # SECCIÓN 2: ARQUITECTURA POR CAPAS
    # =========================================================================
    story.append(Paragraph("2. Arquitectura por Capas y Estructura de Carpetas", styles["h1"]))
    story.append(
        Paragraph(
            "El proyecto adopta una <b>arquitectura por capas con layout src/</b>, separando claramente "
            "la presentación, el dominio de negocio, los adaptadores de proveedores externos, la configuración, "
            "las pruebas unitarias y la documentación:",
            styles["body"],
        )
    )

    arch_rows = [
        ["main.py", "Punto de entrada único", "Inicia la app de escritorio (--gui), consola (--cli) o web (--web)."],
        ["anime_downloader/config.py", "Configuración central", "Rutas base, cabeceras HTTP, 40+ géneros y 6 categorías multimedia."],
        ["core/agent.py", "Dominio — Agente IA", "Clasificador Naive Bayes, alias de franquicias, organización, SHA-256 e índice multi-disco."],
        ["core/downloader.py", "Dominio — Motor Descarga", "Streaming HTTP/yt-dlp, velocímetro MB/s, ETA, portadas e integridad MP4."],
        ["core/security.py", "Dominio — Seguridad AppSec", "Anti-SSRF/DNS, TLS estricto, Magic Bytes anti-malware, anti-Path Traversal y cuotas de disco."],
        ["providers/service.py", "Orquestador Multi-Fuente", "Failover entre JKAnime, TioAnime, AnimeFLV, Internet Archive y yt-dlp."],
        ["providers/*.py", "Adaptadores Externos", "jkanime.py, tioanime.py, animeflv.py, internet_archive.py y extractors.py."],
        ["ui/desktop.py", "Presentación Escritorio", "GUI Tkinter de 5 pestañas, barras individuales, gestor multi-disco y biblioteca."],
        ["ui/themes.py & ui/i18n.py", "Temas e Idiomas", "8 paletas en vivo + acento personalizado y traducción instantánea ES / EN / PT."],
        ["ui/cli.py & ui/web.py", "Interfaces Alternas", "Consola interactiva (Rich) e interfaz web local segura (Flask + SSE)."],
        ["tests/", "Calidad y Seguridad", "test_architecture.py y test_security.py (17 pruebas automatizadas)."],
        ["documentacion/", "Documentación Oficial", "Manual PDF firmado (@HCA-3), script generador reproducible y guía rápida."],
    ]
    story.append(make_table(["Módulo / Carpeta", "Capa", "Responsabilidad Principal"], arch_rows, [4.8 * cm, 3.6 * cm, 9.4 * cm], styles))
    story.append(PageBreak())

    # =========================================================================
    # SECCIÓN 3: MULTI-CATEGORÍA Y PROVEEDORES
    # =========================================================================
    story.append(Paragraph("3. Catálogo Multi-Categoría y Proveedores de Contenido", styles["h1"]))
    story.append(
        Paragraph(
            "La aplicación integra un servicio unificado (<b>UnifiedAnimeService</b>) que combina fuentes "
            "especializadas de anime con la API oficial de <b>Internet Archive (archive.org)</b> para descargar "
            "contenido abierto y legal en múltiples categorías:",
            styles["body"],
        )
    )
    cat_rows = [
        ["Anime (Sub Español)", "JKAnime, TioAnime, AnimeFLV + yt-dlp", "40+ géneros, franquicias completas (Temporadas, Películas, OVAs) y rescate automático de capítulos faltantes."],
        ["Series de TV Clásicas", "Internet Archive (API oficial)", "Sci-Fi, Misterio, Comedia, Western y Drama de archivo abierto en MP4 directo."],
        ["Cine y Películas", "Internet Archive (Feature Films)", "Cine Clásico, Terror, Acción, Ciencia Ficción, Comedia y Cine Mudo."],
        ["Dibujos Animados", "Internet Archive (Animation)", "Caricaturas clásicas, animación retro, cortos animados y stop-motion."],
        ["Documentales y Ciencia", "Internet Archive / NASA / Prelinger", "Ciencia, Espacio (NASA), Historia, Naturaleza y Tecnología."],
        ["Cursos y Educación", "Internet Archive (MIT / Educativo)", "Programación, Matemáticas, Física, Idiomas y Clases Universitarias."],
    ]
    story.append(make_table(["Categoría", "Proveedor(es)", "Cobertura y Subgéneros"], cat_rows, [4.0 * cm, 4.4 * cm, 9.4 * cm], styles))
    story.append(Spacer(1, 0.35 * cm))

    # =========================================================================
    # SECCIÓN 4: AGENTE IA ORGANIZADOR
    # =========================================================================
    story.append(Paragraph("4. Agente IA Organizador, Clasificador y Anti-Duplicados", styles["h1"]))
    story.append(
        Paragraph(
            "El módulo <b>AnimeOrganizerAgent</b> (src/anime_downloader/core/agent.py) opera de forma local "
            "con memoria persistente (<i>agent_memory.json</i>) y realiza cinco tareas clave de forma autónoma:",
            styles["body"],
        )
    )
    agent_bullets = [
        "<b>Clasificador Naive Bayes + Reglas Heurísticas:</b> Clasifica entregas en <i>Temporada X</i>, <i>Películas</i>, <i>OVAs</i> o <i>Especiales</i> y aprende nuevas muestras de la biblioteca del usuario.",
        "<b>Normalización de Franquicias (Alias + Fuzzy Matching):</b> Unifica nombres en Romaji, Inglés y Español (ej. <i>Attack on Titan</i> = <i>Shingeki no Kyojin</i>) para no crear carpetas duplicadas.",
        "<b>Organización Jerárquica Automática:</b> Estructura limpia <i>[Carpeta] / [Categoría o Género] / [Franquicia] / [Temporada X, Películas, OVAs, cover.jpg]</i> (configurable en Ajustes).",
        "<b>Deduplicación Triple:</b> Verifica número de capítulo, similitud de franquicia entre géneros y huella digital rápida <b>SHA-256 parcial</b> (primeros 64 KB + centro + últimos 64 KB).",
        "<b>Revisión y Rescate de Capítulos Faltantes:</b> Al iniciar (o con el botón <i>Revisar Capítulos</i>) audita toda la colección, detecta episodios faltantes y ejecuta hasta 2 pases de rescate rotando proveedores y servidores alternativos.",
    ]
    for b in agent_bullets:
        story.append(Paragraph(f"• {b}", styles["bullet"]))
    story.append(PageBreak())

    # =========================================================================
    # SECCIÓN 5: ALMACENAMIENTO MULTI-DISCO / MEMORIAS USB
    # =========================================================================
    story.append(Paragraph("5. Almacenamiento Multi-Disco / Memorias USB (Online y Offline)", styles["h1"]))
    story.append(
        Paragraph(
            "Para usuarios que almacenan sus series en varias memorias USB, tarjetas SD o discos duros externos, "
            "el sistema incorpora un <b>Gestor de Dispositivos Vinculados</b> accesible desde <b>Ajustes → Discos / Memorias</b>:",
            styles["body"],
        )
    )
    storage_rows = [
        ["Detección de Unidades", "Detecta automáticamente memorias USB, discos externos y locales en Windows mostrando etiqueta y GB libres/totales."],
        ["Vinculación Segura", "Valida cada carpeta con validate_safe_directory() y la indexa inmediatamente en storage_index."],
        ["Anti-Duplicados Online", "Al descargar en un disco nuevo, revisa en vivo todos los discos vinculados conectados antes de bajar cada serie o capítulo."],
        ["Anti-Duplicados Offline", "Conserva en storage_index el inventario de memorias desconectadas: si retiras la USB #1 y conectas la USB #2, nunca repetirá capítulos ya guardados en la USB #1."],
        ["Cambio Automático de Disco", "Si el disco activo se queda sin espacio libre o se desconecta, cambia automáticamente al disco vinculado conectado con mayor espacio disponible."],
        ["Biblioteca Unificada", "La pestaña Biblioteca y el conteo superior integran todas las unidades conectadas indicando la letra de unidad (ej. [C:+E:])."],
    ]
    story.append(make_table(["Capacidad Multi-Disco", "Comportamiento del Sistema"], storage_rows, [4.6 * cm, 13.2 * cm], styles))
    story.append(Spacer(1, 0.3 * cm))

    # =========================================================================
    # SECCIÓN 6: SEGURIDAD APPSEC
    # =========================================================================
    story.append(Paragraph("6. Seguridad Defensiva de Descargas (Ingeniería AppSec)", styles["h1"]))
    story.append(
        Paragraph(
            "Cada descarga HTTP, portada e invocación de <i>yt-dlp</i> atraviesa controles defensivos "
            "implementados en <b>core/security.py</b> y verificados por pruebas automatizadas en <b>tests/test_security.py</b>:",
            styles["body"],
        )
    )
    sec_rows = [
        ["Anti-SSRF y Redirecciones", "Solo permite http/https; resuelve DNS en cada salto bloqueando localhost, 127.0.0.1, redes LAN privadas, IPv6 link-local y metadatos cloud (169.254.169.254)."],
        ["Verificación TLS Estricta", "Certificados HTTPS validados siempre (verify=True en requests y nocheckcertificate=False, ignoreconfig=True, noplaylist=True en yt-dlp)."],
        ["Inspección Magic Bytes", "Bloquea desde el primer bloque descargado ejecutables PE/EXE (MZ), ELF, Mach-O, scripts (#!), HTML, ZIP y PDF disfrazados de .mp4 o .jpg."],
        ["Confinamiento de Rutas", "Previene Path Traversal (..), enlaces simbólicos, caracteres Unicode RLO (U+202E), nombres reservados de Windows (CON, NUL, PRN) y carpetas del sistema."],
        ["Cuotas y Espacio Libre", "Límite configurable de tamaño máximo por archivo (1–16 GB, por defecto 4 GB) y reserva mínima de disco libre (64–4096 MB, por defecto 256 MB)."],
        ["Protección Web (Flask)", "Renderizado DOM sin innerHTML inseguro contra XSS y cabeceras HTTP defensivas (X-Content-Type-Options, X-Frame-Options, Referrer-Policy)."],
    ]
    story.append(make_table(["Control AppSec", "Protección Implementada"], sec_rows, [4.5 * cm, 13.3 * cm], styles))
    story.append(PageBreak())

    # =========================================================================
    # SECCIÓN 7: INTERFAZ, TEMAS, AJUSTES E IDIOMAS
    # =========================================================================
    story.append(Paragraph("7. Interfaz de Escritorio, Temas, Ajustes e Idiomas (i18n)", styles["h1"]))
    story.append(
        Paragraph(
            "La interfaz de escritorio (<b>ui/desktop.py</b>) está optimizada para pantallas estándar "
            "(desde 1366×768 en adelante) con diseño en dos columnas: <b>5 pestañas de control</b> a la izquierda "
            "y el panel de <b>descargas activas con barras individuales + registro en vivo</b> a la derecha.",
            styles["body"],
        )
    )
    ui_rows = [
        ["Categorías", "Selecciona categoría (Anime, Series TV, Cine, Caricaturas, Documentales, Cursos), subgénero, cantidad y opciones de franquicia."],
        ["Buscar", "Búsqueda unificada por título en todas las categorías o filtrada, con indicador de series ya descargadas (online u offline)."],
        ["Biblioteca", "Explora tu colección en todos los discos conectados, filtra en tiempo real, reproduce episodios y marca capítulos vistos."],
        ["Agente IA", "Métricas de duplicados evitados, organización con 1 clic, revisión de faltantes, recomendador y chat conversacional."],
        ["Ajustes (Ctrl+,)", "Idioma en vivo (ES/EN/PT), 8 temas + color de acento, descargas paralelas (1–4), portadas, MP4 guard, límites GB/MB y gestor de discos USB."],
    ]
    story.append(make_table(["Pestaña", "Funcionalidad Principal"], ui_rows, [3.6 * cm, 14.2 * cm], styles))
    story.append(Spacer(1, 0.25 * cm))

    story.append(Paragraph("Temas de Color y Atajos de Teclado", styles["h2"]))
    story.append(
        Paragraph(
            "<b>8 Temas integrados en vivo (ui/themes.py):</b> Catppuccin Mocha, Cyberpunk Neón, Tokyo Night, "
            "Drácula Púrpura, Esmeralda Hacker, Atardecer Anime, Sakura Claro y Blanco Minimal, además del selector "
            "de color de acento personalizado.",
            styles["body"],
        )
    )
    story.append(
        Paragraph(
            "<b>Atajos de teclado:</b> <b>Ctrl+F</b> (enfocar búsqueda) • <b>Ctrl+T</b> (rotar tema de color) • "
            "<b>Ctrl+,</b> (abrir Ajustes) • <b>Ctrl+L</b> (limpiar registro) • <b>F5</b> (actualizar biblioteca y estadísticas).",
            styles["body"],
        )
    )
    story.append(Spacer(1, 0.3 * cm))

    # =========================================================================
    # SECCIÓN 8: INSTALACIÓN, EJECUCIÓN Y PRUEBAS
    # =========================================================================
    story.append(Paragraph("8. Instalación, Ejecución y Pruebas Automatizadas", styles["h1"]))
    story.append(Paragraph("Instalación en Windows (PowerShell):", styles["h2"]))
    story.append(
        Paragraph(
            "python -m venv .venv<br/>"
            ".\\.venv\\Scripts\\pip.exe install -r requirements.txt",
            styles["code"],
        )
    )
    story.append(Paragraph("Modos de ejecución:", styles["h2"]))
    story.append(
        Paragraph(
            ".\\.venv\\Scripts\\python.exe main.py          # Aplicación de Escritorio (recomendado)<br/>"
            ".\\.venv\\Scripts\\python.exe main.py --cli    # Modo Consola Interactiva (Rich)<br/>"
            ".\\.venv\\Scripts\\python.exe main.py --web    # Modo Web Local (Flask)<br/>"
            ".\\.venv\\Scripts\\python.exe -m unittest discover -s tests -v   # Ejecutar 17 pruebas",
            styles["code"],
        )
    )
    story.append(Paragraph("Regenerar esta documentación PDF:", styles["h2"]))
    story.append(
        Paragraph(
            ".\\.venv\\Scripts\\python.exe documentacion\\generar_pdf.py",
            styles["code"],
        )
    )
    story.append(Spacer(1, 0.4 * cm))
    story.append(
        make_callout(
            f"<b>Firma de Autoría y Control de Versiones:</b> Documentación elaborada y verificada para el "
            f"repositorio oficial de <b>{GIT_HANDLE}</b> ({GIT_REPO}). Todos los cambios del proyecto se "
            "mantienen en commits atómicos independientes en la rama <b>main</b>.",
            styles,
            bg=C_SUCCESS_BG,
            border_col=C_SUCCESS,
        )
    )

    doc.build(story, canvasmaker=NumberedBrandedCanvas)


def main():
    docs_dir = Path(__file__).resolve().parent
    pdf_path = docs_dir / f"Documentacion_Series_Anime_Downloader_Pro_{GIT_USER}.pdf"
    build_pdf(pdf_path)
    size_kb = os.path.getsize(pdf_path) / 1024
    print(f"PDF generado correctamente: {pdf_path} ({size_kb:.1f} KB)")


if __name__ == "__main__":
    main()
