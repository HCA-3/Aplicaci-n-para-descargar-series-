#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Interfaz Gráfica de Escritorio (GUI) para Anime Downloader Pro.
Incluye todas las mejoras avanzadas:
- Descargas paralelas multi-hilo (1 a 4 capítulos simultáneos) con Velocímetro (MB/s) y ETA
- 3 Fuentes integradas (JKAnime + TioAnime + AnimeFLV) + respaldo universal con yt-dlp
- Verificación de integridad de archivos MP4 y descarga automática de portadas (cover.jpg)
- Pestaña '📺 Mi Biblioteca' con reproductor integrado y control de capítulos vistos (✓ Visto)
- Agente Inteligente con conteo al inicio, detección de capítulos faltantes y recomendador por gustos
- Cancelación instantánea y persistencia automática de configuración
"""

import os
import sys
import time
import ctypes
from ctypes import wintypes
import threading
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed
import tkinter as tk
from tkinter import colorchooser, filedialog, messagebox, ttk

from anime_downloader.config import (
    ANIME_GENRES,
    DEFAULT_CATEGORY_NAME,
    DEFAULT_DOWNLOADS_DIR,
    MEDIA_CATEGORIES,
)
from anime_downloader.core.agent import AnimeOrganizerAgent
from anime_downloader.core.downloader import (
    download_cover_image,
    download_file,
    sanitize_filename,
    verify_mp4_integrity,
)
from anime_downloader.core.security import (
    SecurityError,
    configure_security_limits,
    validate_safe_directory,
)
from anime_downloader.providers.service import UnifiedAnimeService
from anime_downloader.ui.i18n import (
    DEFAULT_LANGUAGE,
    get_language_code,
    get_language_label,
    get_language_labels,
    tr,
)
from anime_downloader.ui.themes import DEFAULT_THEME_NAME, get_theme, get_theme_names


class ToolTip:
    """Tooltip interactivo ligero que adopta los colores del tema activo."""

    def __init__(self, widget, text, app_ref):
        self.widget = widget
        self.text = text
        self.app_ref = app_ref
        self.tip_win = None
        self._after_id = None
        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Leave>", self._hide, add="+")
        widget.bind("<ButtonPress>", self._hide, add="+")

    def _schedule(self, _event=None):
        self._cancel()
        self._after_id = self.widget.after(380, self._show)

    def _cancel(self):
        if self._after_id:
            try:
                self.widget.after_cancel(self._after_id)
            except Exception:
                pass
            self._after_id = None

    def _show(self):
        if self.tip_win or not self.widget.winfo_exists():
            return
        x = self.widget.winfo_rootx() + 12
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 6
        self.tip_win = tw = tk.Toplevel(self.widget)
        tw.wm_overrideredirect(True)
        tw.wm_geometry(f"+{x}+{y}")
        tw.attributes("-topmost", True)
        frame = tk.Frame(tw, bg=self.app_ref.card_border, padx=1, pady=1)
        frame.pack()
        lbl = tk.Label(
            frame,
            text=self.text,
            bg=self.app_ref.card_alt,
            fg=self.app_ref.fg_color,
            font=("Segoe UI", 8),
            padx=8,
            pady=4,
            justify=tk.LEFT,
        )
        lbl.pack()

    def _hide(self, _event=None):
        self._cancel()
        if self.tip_win:
            try:
                self.tip_win.destroy()
            except Exception:
                pass
            self.tip_win = None


def get_work_area():
    """Obtiene el área útil del escritorio en Windows (descontando la barra de tareas)."""
    if sys.platform == "win32":
        try:
            rect = wintypes.RECT()
            ctypes.windll.user32.SystemParametersInfoW(48, 0, ctypes.byref(rect), 0)
            w = rect.right - rect.left
            h = rect.bottom - rect.top
            if w > 0 and h > 0:
                return rect.left, rect.top, w, h
        except Exception:
            pass
    return None


class AnimeDownloaderApp:
    def __init__(self, root):
        self.root = root
        self.root.title("🎬 Series & Anime Downloader Pro — Multi-Categoría + 🤖 Agente IA")

        # Ajuste inteligente de dimensiones según el área de trabajo de la pantalla
        work_area = get_work_area()
        if work_area:
            wa_x, wa_y, wa_w, wa_h = work_area
        else:
            wa_x, wa_y = 0, 0
            wa_w = self.root.winfo_screenwidth()
            wa_h = self.root.winfo_screenheight() - 48

        win_w = min(1060, wa_w - 40)
        win_h = min(640, wa_h - 40)
        pos_x = wa_x + max(0, (wa_w - win_w) // 2)
        pos_y = wa_y + max(0, (wa_h - win_h - 28) // 2)

        self.root.geometry(f"{win_w}x{win_h}+{pos_x}+{pos_y}")
        self.root.minsize(900, 560)

        # Inicializar Agente Inteligente, Configuración Persistente y Servicio Multi-Fuente
        self.agent = AnimeOrganizerAgent()
        user_cfg = self.agent.get_user_config()
        self.destination_dir = os.path.abspath(user_cfg.get("destination_dir") or str(DEFAULT_DOWNLOADS_DIR))

        # Idioma activo y registro dinámico de widgets traducibles (i18n en vivo)
        self.current_lang = get_language_code(user_cfg.get("language") or DEFAULT_LANGUAGE)
        self._i18n_bindings = []
        self.root.title(self._t("window_title"))

        # Aplicar límites de seguridad y almacenamiento configurados por el usuario
        configure_security_limits(
            max_video_gb=user_cfg.get("max_video_gb", 4),
            min_free_disk_mb=user_cfg.get("min_free_disk_mb", 256),
        )

        # Variables persistentes de configuración avanzada
        self.var_download_covers = tk.BooleanVar(value=bool(user_cfg.get("download_covers", True)))
        self.var_auto_check_missing = tk.BooleanVar(value=bool(user_cfg.get("auto_check_missing", True)))
        self.var_separate_by_genre = tk.BooleanVar(value=bool(user_cfg.get("separate_by_genre", True)))
        self.var_strict_mp4_security = tk.BooleanVar(value=bool(user_cfg.get("strict_mp4_security", True)))
        self.var_auto_switch_storage = tk.BooleanVar(value=bool(user_cfg.get("auto_switch_storage", True)))
        self.var_max_video_gb = tk.StringVar(value=str(user_cfg.get("max_video_gb", 4)))
        self.var_min_free_disk_mb = tk.StringVar(value=str(user_cfg.get("min_free_disk_mb", 256)))

        # Cargar tema guardado (con acento personalizado opcional)
        self.current_theme_name = user_cfg.get("theme") or DEFAULT_THEME_NAME
        if self.current_theme_name not in get_theme_names():
            self.current_theme_name = DEFAULT_THEME_NAME
        self.custom_accent = user_cfg.get("custom_accent")
        self._load_theme_palette(self.current_theme_name, self.custom_accent)

        self.root.configure(bg=self.bg_color)

        self.service = UnifiedAnimeService(agent=self.agent)

        # Control de sesiones de descarga para cancelación instantánea y reinicio inmediato
        self.download_session_id = 0
        self.stop_requested = False
        self.is_downloading = False
        self.pending_episodes_queue = []
        self.task_bars = {}  # task_key -> {"frame", "lbl_title", "lbl_stats", "bar"}

        # Historial estructurado de logs para filtrado interactivo
        self.log_history = []  # [(timestamp, message, tag), ...]
        self.active_log_filter = "all"
        self._toast_after_id = None

        # Estado de búsqueda individual y de Mi Biblioteca
        self.individual_results = []
        self.individual_selected = None
        self.individual_episodes = []

        self.library_animes = []
        self.filtered_library_animes = []
        self.selected_lib_anime = None
        self.selected_lib_episodes = []  # [(subfolder, ep_num, filepath), ...]

        self._apply_styles()
        self._build_ui(user_cfg)
        self._bind_shortcuts()

        # Al iniciar: mostrar conteo de series, cargar biblioteca y (si está activado) revisar faltantes
        if self.var_auto_check_missing.get():
            self.root.after(200, lambda: self.run_startup_inspection(prompt_user=True))
        else:
            self.root.after(200, self._startup_inventory_only)

    def _load_theme_palette(self, theme_name, custom_accent=None):
        p = get_theme(theme_name, custom_accent=custom_accent)
        self.theme_palette = p
        self.bg_base = p["bg_base"]
        self.bg_color = p["bg_color"]
        self.card_color = p["card_color"]
        self.card_alt = p["card_alt"]
        self.card_border = p["card_border"]
        self.fg_color = p["fg_color"]
        self.fg_muted = p["fg_muted"]
        self.accent_color = p["accent_color"]
        self.accent_hover = p["accent_hover"]
        self.accent_fg = p["accent_fg"]
        self.success_color = p["success_color"]
        self.success_hover = p["success_hover"]
        self.danger_color = p["danger_color"]
        self.danger_hover = p["danger_hover"]
        self.warning_color = p["warning_color"]
        self.warning_hover = p["warning_hover"]

    def _t(self, key, **kwargs):
        return tr(key, lang=self.current_lang, **kwargs)

    def _bind_i18n(self, widget, key):
        self._i18n_bindings.append((widget, key))
        return widget

    def _startup_inventory_only(self):
        dest = self.folder_var.get().strip() or self.destination_dir
        self.agent.index_all_linked_storages(primary_dir=dest)
        inv = self.agent.get_library_inventory(dest, include_linked=True)
        self._refresh_agent_stats_ui(inv)
        self.refresh_library_tab(inv)
        self._refresh_storage_summary_label()

    def apply_language(self, lang_code, save=True, notify=True):
        """Cambia el idioma de toda la interfaz de escritorio en vivo sin reiniciar."""
        code = get_language_code(lang_code)
        self.current_lang = code
        self.root.title(self._t("window_title"))

        if hasattr(self, "notebook"):
            tab_keys = ["tab_categories", "tab_search", "tab_library", "tab_agent", "tab_settings"]
            for idx, tkey in enumerate(tab_keys):
                if idx < self.notebook.index("end"):
                    self.notebook.tab(idx, text=self._t(tkey))

        for widget, key in list(self._i18n_bindings):
            try:
                if widget.winfo_exists():
                    widget.config(text=self._t(key))
            except Exception:
                pass

        if hasattr(self, "combo_language"):
            expected_lbl = get_language_label(code)
            if self.combo_language.get() != expected_lbl:
                self.combo_language.set(expected_lbl)

        if hasattr(self, "combo_category") and hasattr(self, "quick_genre_frame"):
            self._rebuild_quick_genre_chips(self.combo_category.get())

        if hasattr(self, "lbl_toast") and not notify:
            self.lbl_toast.config(text=self._t("footer_shortcuts"), foreground=self.fg_muted)

        if save:
            self._save_current_settings()

        if notify:
            self.show_toast(self._t("toast_lang_changed", language=get_language_label(code)), level="success")

    def on_language_selected(self, _event=None):
        if hasattr(self, "combo_language"):
            chosen = self.combo_language.get()
            if chosen:
                self.apply_language(chosen, save=True, notify=True)

    def _add_tooltip(self, widget, text):
        ToolTip(widget, text, self)

    def _bind_shortcuts(self):
        self.root.bind("<Control-f>", lambda e: self._shortcut_focus_search())
        self.root.bind("<Control-F>", lambda e: self._shortcut_focus_search())
        self.root.bind("<Control-t>", lambda e: self.cycle_theme())
        self.root.bind("<Control-T>", lambda e: self.cycle_theme())
        self.root.bind("<Control-l>", lambda e: self.clear_logs())
        self.root.bind("<Control-L>", lambda e: self.clear_logs())
        self.root.bind("<Control-comma>", lambda e: self.notebook.select(4))
        self.root.bind("<F5>", lambda e: self._shortcut_refresh())

    def _shortcut_focus_search(self):
        self.notebook.select(1)
        self.entry_search.focus_set()
        self.entry_search.select_range(0, tk.END)

    def _shortcut_refresh(self):
        self._refresh_agent_stats_ui()
        self.refresh_library_tab()
        self.show_toast("🔄 Biblioteca y estadísticas actualizadas.", level="info")

    def show_toast(self, message, level="info", duration_ms=3200):
        """Muestra una notificación interactiva no bloqueante en la barra inferior."""
        if not hasattr(self, "lbl_toast"):
            return
        color_map = {
            "info": self.accent_color,
            "success": self.success_color,
            "warn": self.warning_color,
            "error": self.danger_color,
        }
        fg = color_map.get(level, self.accent_color)
        self.lbl_toast.config(text=message, foreground=fg)
        if self._toast_after_id:
            try:
                self.root.after_cancel(self._toast_after_id)
            except Exception:
                pass
        self._toast_after_id = self.root.after(
            duration_ms,
            lambda: self.lbl_toast.config(
                text=self._t("footer_shortcuts"),
                foreground=self.fg_muted,
            ),
        )

    def apply_theme(self, theme_name, custom_accent=None, save=True, notify=True):
        """Aplica un tema de color completo en vivo a toda la aplicación sin reiniciar."""
        self.current_theme_name = theme_name
        self.custom_accent = custom_accent
        self._load_theme_palette(theme_name, custom_accent=custom_accent)
        self._apply_styles()
        self.root.configure(bg=self.bg_color)
        self._retheme_tk_widgets(self.root)

        if hasattr(self, "combo_theme") and self.combo_theme.get() != theme_name:
            self.combo_theme.set(theme_name)
        if hasattr(self, "combo_theme_settings") and self.combo_theme_settings.get() != theme_name:
            self.combo_theme_settings.set(theme_name)

        if hasattr(self, "log_text"):
            self.log_text.tag_configure("success", foreground=self.success_color)
            self.log_text.tag_configure("error", foreground=self.danger_color)
            self.log_text.tag_configure("warn", foreground=self.warning_color)
            self.log_text.tag_configure("accent", foreground=self.accent_color)
            self.log_text.tag_configure("muted", foreground=self.fg_muted)

        if hasattr(self, "agent_reply_text"):
            self.agent_reply_text.config(fg=self.success_color)

        if hasattr(self, "spin_parallel"):
            self.spin_parallel.config(fg=self.accent_color)
        if hasattr(self, "spin_parallel_settings"):
            self.spin_parallel_settings.config(fg=self.accent_color)

        if save:
            self._save_current_settings()

        if notify:
            accent_note = f" + acento {custom_accent}" if custom_accent else ""
            self.show_toast(f"🎨 Tema aplicado: {theme_name}{accent_note}", level="success")

    def _retheme_tk_widgets(self, widget):
        """Actualiza recursivamente todos los widgets nativos tk.* al cambiar de tema."""
        for child in widget.winfo_children():
            cls = child.winfo_class()
            try:
                if cls == "Frame":
                    # Los tk.Frame usados como borde exterior de tarjetas usan card_border
                    child.config(bg=self.card_border)
                elif cls == "Entry":
                    child.config(
                        bg=self.bg_base,
                        fg=self.fg_color,
                        insertbackground=self.fg_color,
                        highlightbackground=self.card_border,
                        highlightcolor=self.accent_color,
                    )
                elif cls == "Spinbox":
                    child.config(
                        bg=self.bg_base,
                        fg=self.fg_color,
                        buttonbackground=self.card_alt,
                        insertbackground=self.fg_color,
                        highlightbackground=self.card_border,
                    )
                elif cls == "Listbox":
                    child.config(
                        bg=self.bg_base,
                        fg=self.fg_color,
                        selectbackground=self.accent_color,
                        selectforeground=self.accent_fg,
                        highlightbackground=self.card_border,
                    )
                elif cls == "Text":
                    child.config(
                        bg=self.bg_base,
                        fg=self.fg_color,
                        insertbackground=self.fg_color,
                        highlightbackground=self.card_border,
                    )
            except Exception:
                pass
            self._retheme_tk_widgets(child)

    def on_theme_selected(self, _event=None):
        chosen = self.combo_theme.get()
        if chosen:
            self.apply_theme(chosen, custom_accent=None, save=True, notify=True)

    def on_theme_selected_settings(self, _event=None):
        if hasattr(self, "combo_theme_settings"):
            chosen = self.combo_theme_settings.get()
            if chosen:
                self.apply_theme(chosen, custom_accent=None, save=True, notify=True)

    def reset_custom_accent(self):
        """Quita el color de acento personalizado y restaura el color original del tema."""
        self.apply_theme(self.current_theme_name, custom_accent=None, save=True, notify=True)

    def pick_custom_accent(self):
        """Abre el selector de color nativo para elegir un color de acento personalizado."""
        _, hex_color = colorchooser.askcolor(
            color=self.accent_color,
            title="🎨 Elige tu color de acento personalizado",
            parent=self.root,
        )
        if hex_color:
            self.apply_theme(self.current_theme_name, custom_accent=hex_color.lower(), save=True, notify=True)

    def cycle_theme(self):
        """Alterna al siguiente tema disponible (atajo Ctrl+T)."""
        names = get_theme_names()
        idx = (names.index(self.current_theme_name) + 1) % len(names) if self.current_theme_name in names else 0
        self.apply_theme(names[idx], custom_accent=None, save=True, notify=True)

    def _apply_styles(self):
        style = ttk.Style()
        style.theme_use("clam")

        # Configuración de colores para el menú desplegable del Combobox
        self.root.option_add("*TCombobox*Listbox*Background", self.card_alt)
        self.root.option_add("*TCombobox*Listbox*Foreground", self.fg_color)
        self.root.option_add("*TCombobox*Listbox*selectBackground", self.accent_color)
        self.root.option_add("*TCombobox*Listbox*selectForeground", self.accent_fg)
        self.root.option_add("*TCombobox*Listbox*Font", ("Segoe UI", 9))

        # Contenedores
        style.configure("TFrame", background=self.bg_color)
        style.configure("Card.TFrame", background=self.card_color)
        style.configure("Inner.TFrame", background=self.card_alt)

        # Textos
        style.configure("TLabel", background=self.bg_color, foreground=self.fg_color, font=("Segoe UI", 9))
        style.configure("Card.TLabel", background=self.card_color, foreground=self.fg_color, font=("Segoe UI", 9))
        style.configure("Inner.TLabel", background=self.card_alt, foreground=self.fg_color, font=("Segoe UI", 9))
        style.configure("Title.TLabel", font=("Segoe UI", 15, "bold"), foreground=self.accent_color, background=self.bg_color)
        style.configure("Header.TLabel", font=("Segoe UI", 10, "bold"), foreground=self.accent_color, background=self.card_color)
        style.configure("Sub.TLabel", font=("Segoe UI", 9), foreground=self.fg_muted, background=self.bg_color)
        style.configure("CardSub.TLabel", font=("Segoe UI", 8), foreground=self.fg_muted, background=self.card_color)
        style.configure("InnerSub.TLabel", font=("Segoe UI", 8), foreground=self.fg_muted, background=self.card_alt)
        style.configure("Badge.TLabel", font=("Segoe UI", 8, "bold"), foreground=self.success_color, background=self.card_color, padding=(8, 4))
        style.configure("StatusBar.TLabel", font=("Segoe UI", 8), foreground=self.fg_muted, background=self.card_color, padding=(8, 3))

        # Botones
        style.configure(
            "TButton", font=("Segoe UI", 9, "bold"), padding=(9, 5),
            background=self.accent_color, foreground=self.accent_fg, borderwidth=0
        )
        style.map(
            "TButton",
            background=[("active", self.accent_hover), ("disabled", self.card_border)],
            foreground=[("disabled", self.fg_muted)]
        )

        style.configure(
            "Secondary.TButton", font=("Segoe UI", 9, "bold"), padding=(8, 5),
            background=self.card_alt, foreground=self.fg_color, borderwidth=1, bordercolor=self.card_border
        )
        style.map("Secondary.TButton", background=[("active", self.card_border)])

        style.configure(
            "Pending.TButton", font=("Segoe UI", 9, "bold"), padding=(8, 5),
            background=self.warning_color, foreground="#11111b", borderwidth=0
        )
        style.map(
            "Pending.TButton",
            background=[("active", self.warning_hover), ("disabled", self.card_alt)],
            foreground=[("disabled", self.fg_muted)]
        )

        style.configure(
            "Chip.TButton", font=("Segoe UI", 8, "bold"), padding=(5, 2),
            background=self.card_alt, foreground=self.fg_muted, borderwidth=0
        )
        style.map(
            "Chip.TButton",
            background=[("active", self.accent_color)],
            foreground=[("active", self.accent_fg)]
        )

        style.configure(
            "Action.TButton", font=("Segoe UI", 10, "bold"),
            background=self.success_color, foreground="#11111b", padding=(12, 8), borderwidth=0
        )
        style.map(
            "Action.TButton",
            background=[("active", self.success_hover), ("disabled", self.card_border)],
            foreground=[("disabled", self.fg_muted)]
        )

        style.configure(
            "Stop.TButton", font=("Segoe UI", 9, "bold"),
            background=self.danger_color, foreground="#11111b", padding=(10, 6), borderwidth=0
        )
        style.map(
            "Stop.TButton",
            background=[("active", self.danger_hover), ("disabled", self.card_alt)],
            foreground=[("disabled", self.fg_muted)]
        )

        # Combobox
        style.configure(
            "TCombobox",
            fieldbackground=self.card_alt,
            background=self.card_border,
            foreground=self.fg_color,
            arrowcolor=self.accent_color,
            bordercolor=self.card_border,
            lightcolor=self.card_border,
            darkcolor=self.card_border,
            padding=5
        )
        style.map(
            "TCombobox",
            fieldbackground=[("readonly", self.card_alt)],
            foreground=[("readonly", self.fg_color)],
            selectbackground=[("readonly", self.card_alt)],
            selectforeground=[("readonly", self.fg_color)]
        )

        # Pestañas (Notebook)
        style.configure("TNotebook", background=self.bg_color, borderwidth=0, tabmargins=[0, 0, 0, 0])
        style.configure(
            "TNotebook.Tab", background=self.card_alt, foreground=self.fg_muted,
            font=("Segoe UI", 9, "bold"), padding=[8, 5], borderwidth=0
        )
        style.map(
            "TNotebook.Tab",
            background=[("selected", self.accent_color), ("active", self.card_border)],
            foreground=[("selected", self.accent_fg), ("active", self.fg_color)]
        )

        # Barra de progreso individual por descarga
        style.configure(
            "TProgressbar", thickness=10, background=self.accent_color,
            troughcolor=self.bg_base, bordercolor=self.card_border,
            lightcolor=self.accent_color, darkcolor=self.accent_color
        )
        style.configure(
            "Done.Horizontal.TProgressbar", thickness=10, background=self.success_color,
            troughcolor=self.bg_base, bordercolor=self.card_border,
            lightcolor=self.success_color, darkcolor=self.success_color
        )

        # Casillas de verificación (Checkbutton)
        style.configure(
            "TCheckbutton", background=self.card_alt, foreground=self.fg_color,
            font=("Segoe UI", 9), indicatorbackground=self.bg_base,
            indicatorforeground=self.accent_color, padding=2
        )
        style.map(
            "TCheckbutton",
            background=[("active", self.card_alt)],
            indicatorbackground=[("selected", self.accent_color), ("active", self.bg_base)]
        )

        # Scrollbar
        style.configure(
            "Vertical.TScrollbar", background=self.card_border, troughcolor=self.bg_base,
            bordercolor=self.bg_base, arrowcolor=self.fg_muted, relief="flat"
        )
        style.map("Vertical.TScrollbar", background=[("active", self.accent_color)])

    def _build_ui(self, user_cfg):
        main_frame = ttk.Frame(self.root, padding=(12, 10))
        main_frame.pack(fill=tk.BOTH, expand=True)

        # =====================================================================
        # 1. CABECERA SUPERIOR (CON SELECTOR DE TEMAS EN VIVO Y CONTEO)
        # =====================================================================
        header_frame = ttk.Frame(main_frame)
        header_frame.pack(fill=tk.X, pady=(0, 8))

        lbl_title = self._bind_i18n(
            ttk.Label(header_frame, text=self._t("app_header"), style="Title.TLabel"),
            "app_header",
        )
        lbl_title.pack(side=tk.LEFT)

        # Controles interactivos de Tema y Color en vivo
        theme_box = ttk.Frame(header_frame)
        theme_box.pack(side=tk.RIGHT)

        self.lbl_folder_count_badge = ttk.Label(
            theme_box,
            text="📚 0 Animes • 0 Caps",
            style="Badge.TLabel"
        )
        self.lbl_folder_count_badge.pack(side=tk.LEFT, padx=(0, 8))

        ttk.Label(theme_box, text="🎨", style="TLabel").pack(side=tk.LEFT, padx=(0, 3))
        self.combo_theme = ttk.Combobox(
            theme_box,
            values=get_theme_names(),
            font=("Segoe UI", 8, "bold"),
            state="readonly",
            width=16,
        )
        self.combo_theme.set(self.current_theme_name)
        self.combo_theme.pack(side=tk.LEFT, padx=(0, 4))
        self.combo_theme.bind("<<ComboboxSelected>>", self.on_theme_selected)
        self._add_tooltip(self.combo_theme, "Elige entre 8 temas de color (Atajo: Ctrl+T)")

        btn_accent = self._bind_i18n(
            ttk.Button(
                theme_box, text=self._t("btn_color"), width=8, style="Secondary.TButton",
                command=self.pick_custom_accent
            ),
            "btn_color",
        )
        btn_accent.pack(side=tk.LEFT)
        self._add_tooltip(btn_accent, "Personalizar el color de acento principal")

        # =====================================================================
        # 2. BARRA DE CARPETA DE DESTINO Y HILOS PARALELOS (SIEMPRE VISIBLE)
        # =====================================================================
        folder_outer = tk.Frame(main_frame, bg=self.card_border, padx=1, pady=1)
        folder_outer.pack(fill=tk.X, pady=(0, 10))

        folder_card = ttk.Frame(folder_outer, style="Card.TFrame", padding=(10, 7))
        folder_card.pack(fill=tk.X)

        lbl_dest = self._bind_i18n(
            ttk.Label(folder_card, text=self._t("lbl_dest"), style="Header.TLabel"),
            "lbl_dest",
        )
        lbl_dest.pack(side=tk.LEFT, padx=(0, 6))

        self.folder_var = tk.StringVar(value=self.destination_dir)
        self.entry_folder = tk.Entry(
            folder_card, textvariable=self.folder_var, font=("Segoe UI", 9),
            bg=self.bg_base, fg=self.fg_color, insertbackground=self.fg_color,
            relief="flat", highlightthickness=1, highlightbackground=self.card_border,
            highlightcolor=self.accent_color
        )
        self.entry_folder.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=4, padx=(0, 8))
        self.entry_folder.bind("<FocusOut>", lambda e: self._save_current_settings())

        btn_browse = self._bind_i18n(
            ttk.Button(folder_card, text=self._t("btn_browse"), width=11, command=self.choose_folder),
            "btn_browse",
        )
        btn_browse.pack(side=tk.LEFT, padx=(0, 5))
        self._add_tooltip(btn_browse, "Seleccionar la carpeta donde se guardarán tus descargas")

        btn_check_missing_top = self._bind_i18n(
            ttk.Button(
                folder_card, text=self._t("btn_check_chapters"), width=18,
                style="Pending.TButton", command=lambda: self.run_startup_inspection(prompt_user=True, show_if_complete=True)
            ),
            "btn_check_chapters",
        )
        btn_check_missing_top.pack(side=tk.LEFT, padx=(0, 5))
        self._add_tooltip(btn_check_missing_top, "Verifica si faltan episodios y permite descargarlos con el Agente IA")

        btn_organize_quick = self._bind_i18n(
            ttk.Button(
                folder_card, text=self._t("btn_organize"), width=11,
                style="Secondary.TButton", command=self.run_agent_organize
            ),
            "btn_organize",
        )
        btn_organize_quick.pack(side=tk.LEFT, padx=(0, 5))
        self._add_tooltip(btn_organize_quick, "Organiza por género/temporada y elimina duplicados o archivos dañados")

        btn_open = self._bind_i18n(
            ttk.Button(
                folder_card, text=self._t("btn_open"), width=7,
                style="Secondary.TButton", command=self.open_destination_folder
            ),
            "btn_open",
        )
        btn_open.pack(side=tk.LEFT, padx=(0, 8))
        self._add_tooltip(btn_open, "Abrir la carpeta de descargas en el Explorador")

        # Selector de descargas simultáneas (Paralelismo)
        self._bind_i18n(
            ttk.Label(folder_card, text=self._t("lbl_parallel"), style="Card.TLabel"),
            "lbl_parallel",
        ).pack(side=tk.LEFT, padx=(0, 4))
        self.spin_parallel = tk.Spinbox(
            folder_card, from_=1, to=4, font=("Segoe UI", 9, "bold"), width=3,
            bg=self.bg_base, fg=self.accent_color, buttonbackground=self.card_alt,
            relief="flat", highlightthickness=1, highlightbackground=self.card_border,
            command=self._sync_parallel_from_top
        )
        self.spin_parallel.delete(0, tk.END)
        self.spin_parallel.insert(0, str(user_cfg.get("parallel_downloads", 2)))
        self.spin_parallel.pack(side=tk.LEFT, ipady=2)
        self._add_tooltip(self.spin_parallel, "Número de capítulos descargando en paralelo (1 a 4)")

        # =====================================================================
        # 3. ÁREA PRINCIPAL DE DOS COLUMNAS BALANCEADAS
        # =====================================================================
        workspace = ttk.Frame(main_frame)
        workspace.pack(fill=tk.BOTH, expand=True)
        workspace.columnconfigure(0, weight=1, uniform="maincols")
        workspace.columnconfigure(1, weight=1, uniform="maincols")
        workspace.rowconfigure(0, weight=1)

        # --- COLUMNA IZQUIERDA: 5 PESTAÑAS (CATEGORÍAS / BUSCAR / BIBLIOTECA / AGENTE / AJUSTES) ---
        left_col = ttk.Frame(workspace)
        left_col.grid(row=0, column=0, sticky="nsew", padx=(0, 6))

        self.notebook = ttk.Notebook(left_col)
        self.notebook.pack(fill=tk.BOTH, expand=True)

        tab_genre = ttk.Frame(self.notebook)
        tab_search = ttk.Frame(self.notebook)
        tab_library = ttk.Frame(self.notebook)
        tab_agent = ttk.Frame(self.notebook)
        tab_settings = ttk.Frame(self.notebook)

        self.notebook.add(tab_genre, text=self._t("tab_categories"))
        self.notebook.add(tab_search, text=self._t("tab_search"))
        self.notebook.add(tab_library, text=self._t("tab_library"))
        self.notebook.add(tab_agent, text=self._t("tab_agent"))
        self.notebook.add(tab_settings, text=self._t("tab_settings"))

        self._build_genre_tab(tab_genre, user_cfg)
        self._build_search_tab(tab_search)
        self._build_library_tab(tab_library)
        self._build_agent_tab(tab_agent)
        self._build_settings_tab(tab_settings, user_cfg)

        # --- COLUMNA DERECHA: PROGRESO Y CONSOLA EN VIVO ---
        right_col = ttk.Frame(workspace)
        right_col.grid(row=0, column=1, sticky="nsew", padx=(6, 0))

        self._build_right_panel(right_col)

        # =====================================================================
        # 4. BARRA DE ESTADO INTERACTIVA Y NOTIFICACIONES TOAST
        # =====================================================================
        footer_outer = tk.Frame(main_frame, bg=self.card_border, padx=1, pady=1)
        footer_outer.pack(fill=tk.X, pady=(8, 0))

        footer_bar = ttk.Frame(footer_outer, style="Card.TFrame")
        footer_bar.pack(fill=tk.X)

        self.lbl_toast = ttk.Label(
            footer_bar,
            text=self._t("footer_shortcuts"),
            style="StatusBar.TLabel",
        )
        self.lbl_toast.pack(side=tk.LEFT, fill=tk.X, expand=True)

        lbl_sec_badge = self._bind_i18n(
            ttk.Label(
                footer_bar,
                text=self._t("footer_security"),
                style="StatusBar.TLabel",
            ),
            "footer_security",
        )
        lbl_sec_badge.pack(side=tk.RIGHT)

    def _build_genre_tab(self, parent, user_cfg):
        outer = tk.Frame(parent, bg=self.card_border, padx=1, pady=1)
        outer.pack(fill=tk.BOTH, expand=True)

        card = ttk.Frame(outer, style="Card.TFrame", padding=12)
        card.pack(fill=tk.BOTH, expand=True)

        # 1. Selección de Categoría y Subgénero (Anime, Series TV, Cine, Caricaturas, Documentales, Cursos)
        self._bind_i18n(
            ttk.Label(card, text=self._t("cat_step1"), style="Header.TLabel"),
            "cat_step1",
        ).pack(anchor="w", pady=(0, 4))

        cat_row = ttk.Frame(card, style="Card.TFrame")
        cat_row.pack(fill=tk.X, pady=(0, 6))

        cat_names = list(MEDIA_CATEGORIES.keys())
        self.combo_category = ttk.Combobox(
            cat_row, values=cat_names, font=("Segoe UI", 9, "bold"), state="readonly", width=22
        )
        self.combo_category.set(DEFAULT_CATEGORY_NAME)
        self.combo_category.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 6))
        self.combo_category.bind("<<ComboboxSelected>>", self._on_category_changed)
        self._add_tooltip(self.combo_category, "Elige qué tipo de series o contenido deseas explorar")

        genre_names = sorted(list(ANIME_GENRES.keys()))
        self.combo_genre = ttk.Combobox(cat_row, values=genre_names, font=("Segoe UI", 9), state="readonly", width=18)
        self.combo_genre.set("Acción")
        self.combo_genre.pack(side=tk.LEFT, fill=tk.X, expand=True)

        self.quick_genre_frame = ttk.Frame(card, style="Card.TFrame")
        self.quick_genre_frame.pack(fill=tk.X, pady=(0, 10))
        self._rebuild_quick_genre_chips(DEFAULT_CATEGORY_NAME)

        # 2. Cantidad de Títulos
        self._bind_i18n(
            ttk.Label(card, text=self._t("cat_step2"), style="Header.TLabel"),
            "cat_step2",
        ).pack(anchor="w", pady=(0, 4))

        qty_row = ttk.Frame(card, style="Card.TFrame")
        qty_row.pack(fill=tk.X, pady=(0, 10))

        self.spin_count = tk.Spinbox(
            qty_row, from_=1, to=100, font=("Segoe UI", 9, "bold"), width=6,
            bg=self.bg_base, fg=self.fg_color, buttonbackground=self.card_alt,
            insertbackground=self.fg_color, relief="flat",
            highlightthickness=1, highlightbackground=self.card_border
        )
        self.spin_count.delete(0, tk.END)
        self.spin_count.insert(0, "3")
        self.spin_count.pack(side=tk.LEFT, ipady=2, padx=(0, 8))

        self._bind_i18n(
            ttk.Label(qty_row, text=self._t("cat_choose"), style="CardSub.TLabel"),
            "cat_choose",
        ).pack(side=tk.LEFT, padx=(0, 4))
        for preset in [1, 3, 5, 10]:
            lbl_p = f"{preset}x"
            ttk.Button(
                qty_row, text=lbl_p, width=max(4, len(lbl_p) + 1), style="Chip.TButton",
                command=lambda p=preset: self._set_spin_count(p)
            ).pack(side=tk.LEFT, padx=2)

        # 3. Opciones de Franquicia y Agente Anti-Duplicados
        self._bind_i18n(
            ttk.Label(card, text=self._t("cat_step3"), style="Header.TLabel"),
            "cat_step3",
        ).pack(anchor="w", pady=(0, 4))

        opts_box = ttk.Frame(card, style="Inner.TFrame", padding=9)
        opts_box.pack(fill=tk.X, pady=(0, 8))

        self.var_all_seasons = tk.BooleanVar(value=user_cfg.get("all_seasons", True))
        self._bind_i18n(
            ttk.Checkbutton(
                opts_box, text=self._t("chk_all_seasons"),
                variable=self.var_all_seasons, command=self._save_current_settings
            ),
            "chk_all_seasons",
        ).pack(anchor="w", pady=(0, 2))

        self.var_include_movies = tk.BooleanVar(value=user_cfg.get("include_movies", True))
        self._bind_i18n(
            ttk.Checkbutton(
                opts_box, text=self._t("chk_include_movies"),
                variable=self.var_include_movies, command=self._save_current_settings
            ),
            "chk_include_movies",
        ).pack(anchor="w", pady=(0, 2))

        self.var_agent_skip_existing = tk.BooleanVar(value=user_cfg.get("skip_existing", True))
        self._bind_i18n(
            ttk.Checkbutton(
                opts_box, text=self._t("chk_skip_existing"),
                variable=self.var_agent_skip_existing, command=self._save_current_settings
            ),
            "chk_skip_existing",
        ).pack(anchor="w", pady=(0, 5))

        lbl_struct = self._bind_i18n(
            ttk.Label(
                opts_box,
                text=self._t("lbl_struct"),
                style="InnerSub.TLabel",
                wraplength=420
            ),
            "lbl_struct",
        )
        lbl_struct.pack(anchor="w")

        # 4. Botón de Acción Principal
        self.btn_start_genre = self._bind_i18n(
            ttk.Button(
                card, text=self._t("btn_start_cat"),
                style="Action.TButton", command=self.start_genre_download
            ),
            "btn_start_cat",
        )
        self.btn_start_genre.pack(fill=tk.X, side=tk.BOTTOM, pady=(4, 0))

    def _on_category_changed(self, _event=None):
        """Actualiza subgéneros y accesos rápidos al cambiar entre Anime, Series TV, Cine, Documentales, etc."""
        cat_name = self.combo_category.get()
        cat_cfg = MEDIA_CATEGORIES.get(cat_name, {})
        subgenres = list(cat_cfg.get("subgenres", {}).keys())
        if cat_cfg.get("provider") == "anime":
            subgenres = sorted(subgenres)
        self.combo_genre.config(values=subgenres)
        if subgenres:
            self.combo_genre.set(subgenres[0])
        self._rebuild_quick_genre_chips(cat_name)
        self.show_toast(f"📂 Categoría seleccionada: {cat_name}", level="info")

    def _rebuild_quick_genre_chips(self, cat_name):
        for child in self.quick_genre_frame.winfo_children():
            child.destroy()
        ttk.Label(self.quick_genre_frame, text=self._t("cat_quick"), style="CardSub.TLabel").pack(side=tk.LEFT, padx=(0, 4))
        quick_list = MEDIA_CATEGORIES.get(cat_name, {}).get("quick_genres", [])[:4]
        for g_quick in quick_list:
            ttk.Button(
                self.quick_genre_frame, text=g_quick, width=len(g_quick) + 1, style="Chip.TButton",
                command=lambda g=g_quick: self.combo_genre.set(g)
            ).pack(side=tk.LEFT, padx=2)

    def _build_search_tab(self, parent):
        outer = tk.Frame(parent, bg=self.card_border, padx=1, pady=1)
        outer.pack(fill=tk.BOTH, expand=True)

        card = ttk.Frame(outer, style="Card.TFrame", padding=12)
        card.pack(fill=tk.BOTH, expand=True)

        # 1. Barra de búsqueda multi-categoría
        self._bind_i18n(
            ttk.Label(card, text=self._t("search_step1"), style="Header.TLabel"),
            "search_step1",
        ).pack(anchor="w", pady=(0, 4))

        search_cat_row = ttk.Frame(card, style="Card.TFrame")
        search_cat_row.pack(fill=tk.X, pady=(0, 6))
        self._bind_i18n(
            ttk.Label(search_cat_row, text=self._t("search_cat_lbl"), style="CardSub.TLabel"),
            "search_cat_lbl",
        ).pack(side=tk.LEFT, padx=(0, 6))
        search_cats = ["🌐 Todas las Categorías"] + list(MEDIA_CATEGORIES.keys())
        self.combo_search_cat = ttk.Combobox(
            search_cat_row, values=search_cats, font=("Segoe UI", 8, "bold"), state="readonly"
        )
        self.combo_search_cat.set("🌐 Todas las Categorías")
        self.combo_search_cat.pack(side=tk.LEFT, fill=tk.X, expand=True)

        search_row = ttk.Frame(card, style="Card.TFrame")
        search_row.pack(fill=tk.X, pady=(0, 8))

        self.entry_search = tk.Entry(
            search_row, font=("Segoe UI", 9), width=25, bg=self.bg_base, fg=self.fg_color,
            insertbackground=self.fg_color, relief="flat",
            highlightthickness=1, highlightbackground=self.card_border,
            highlightcolor=self.accent_color
        )
        self.entry_search.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=4, padx=(0, 8))
        self.entry_search.bind("<Return>", lambda e: self.search_individual())

        self.btn_search = self._bind_i18n(
            ttk.Button(search_row, text=self._t("btn_search"), width=10, command=self.search_individual),
            "btn_search",
        )
        self.btn_search.pack(side=tk.RIGHT)

        # 2. Lista de resultados con Scrollbar
        self._bind_i18n(
            ttk.Label(card, text=self._t("search_step2"), style="CardSub.TLabel"),
            "search_step2",
        ).pack(anchor="w", pady=(0, 3))

        list_frame = ttk.Frame(card, style="Card.TFrame")
        list_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 8))

        self.listbox_search = tk.Listbox(
            list_frame, font=("Segoe UI", 9), width=35, height=5,
            bg=self.bg_base, fg=self.fg_color,
            selectbackground=self.accent_color, selectforeground=self.accent_fg,
            activestyle="none", relief="flat", highlightthickness=1,
            highlightbackground=self.card_border
        )
        self.listbox_search.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.listbox_search.bind("<<ListboxSelect>>", self.on_select_search_item)
        self.listbox_search.bind("<Double-Button-1>", lambda e: self.start_single_download())

        list_scroll = ttk.Scrollbar(list_frame, orient="vertical", command=self.listbox_search.yview)
        list_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.listbox_search.config(yscrollcommand=list_scroll.set)

        # 3. Opciones del anime seleccionado
        ctrl_box = ttk.Frame(card, style="Inner.TFrame", padding=8)
        ctrl_box.pack(fill=tk.X, pady=(0, 8))

        self.lbl_selected_title = ttk.Label(
            ctrl_box, text=self._t("search_placeholder"),
            style="Inner.TLabel", font=("Segoe UI", 9, "bold"), wraplength=420
        )
        self.lbl_selected_title.pack(anchor="w", pady=(0, 4))

        self.var_search_franchise = tk.BooleanVar(value=True)
        self._bind_i18n(
            ttk.Checkbutton(
                ctrl_box, text=self._t("chk_search_franchise"),
                variable=self.var_search_franchise
            ),
            "chk_search_franchise",
        ).pack(anchor="w", pady=(0, 4))

        ep_row = ttk.Frame(ctrl_box, style="Inner.TFrame")
        ep_row.pack(fill=tk.X)

        self._bind_i18n(
            ttk.Label(ep_row, text=self._t("lbl_episodes"), style="Inner.TLabel"),
            "lbl_episodes",
        ).pack(side=tk.LEFT, padx=(0, 6))

        self.entry_ep_choice = tk.Entry(
            ep_row, font=("Segoe UI", 9, "bold"), width=10, bg=self.bg_base, fg=self.fg_color,
            insertbackground=self.fg_color, relief="flat",
            highlightthickness=1, highlightbackground=self.card_border
        )
        self.entry_ep_choice.insert(0, "Todos")
        self.entry_ep_choice.pack(side=tk.LEFT, ipady=2, padx=(0, 6))

        for ep_preset in ["Todos", "Ultimo", "1-12", "1"]:
            ttk.Button(
                ep_row, text=ep_preset, width=max(4, len(ep_preset) + 1), style="Chip.TButton",
                command=lambda val=ep_preset: self._set_ep_choice(val)
            ).pack(side=tk.LEFT, padx=2)

        # 4. Botón de descarga individual
        self.btn_download_single = self._bind_i18n(
            ttk.Button(
                card, text=self._t("btn_download_single"), style="Action.TButton",
                command=self.start_single_download, state="disabled"
            ),
            "btn_download_single",
        )
        self.btn_download_single.pack(fill=tk.X, side=tk.BOTTOM)

    def _build_library_tab(self, parent):
        """Pestaña '📺 Mi Biblioteca' con lista de series, capítulos vistos y reproductor directo."""
        outer = tk.Frame(parent, bg=self.card_border, padx=1, pady=1)
        outer.pack(fill=tk.BOTH, expand=True)

        card = ttk.Frame(outer, style="Card.TFrame", padding=12)
        card.pack(fill=tk.BOTH, expand=True)

        top_lib = ttk.Frame(card, style="Card.TFrame")
        top_lib.pack(fill=tk.X, pady=(0, 4))
        self._bind_i18n(
            ttk.Label(top_lib, text=self._t("lib_title"), style="Header.TLabel"),
            "lib_title",
        ).pack(side=tk.LEFT)
        self._bind_i18n(
            ttk.Button(
                top_lib, text=self._t("btn_check_missing"), width=13, style="Pending.TButton",
                command=lambda: self.run_startup_inspection(prompt_user=True, show_if_complete=True)
            ),
            "btn_check_missing",
        ).pack(side=tk.RIGHT, padx=(4, 0))
        self._bind_i18n(
            ttk.Button(
                top_lib, text=self._t("btn_refresh"), width=11, style="Chip.TButton",
                command=lambda: self._shortcut_refresh()
            ),
            "btn_refresh",
        ).pack(side=tk.RIGHT)

        # Filtro instantáneo en Mi Biblioteca
        filter_row = ttk.Frame(card, style="Card.TFrame")
        filter_row.pack(fill=tk.X, pady=(0, 6))
        self._bind_i18n(
            ttk.Label(filter_row, text=self._t("lbl_filter"), style="CardSub.TLabel"),
            "lbl_filter",
        ).pack(side=tk.LEFT, padx=(0, 5))
        self.lib_filter_var = tk.StringVar()
        self.lib_filter_var.trace_add("write", lambda *_: self._apply_library_filter())
        self.entry_lib_filter = tk.Entry(
            filter_row, textvariable=self.lib_filter_var, font=("Segoe UI", 9),
            bg=self.bg_base, fg=self.fg_color, insertbackground=self.fg_color,
            relief="flat", highlightthickness=1, highlightbackground=self.card_border,
            highlightcolor=self.accent_color
        )
        self.entry_lib_filter.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=2, padx=(0, 4))
        ttk.Button(
            filter_row, text="✕", width=3, style="Chip.TButton",
            command=lambda: self.lib_filter_var.set("")
        ).pack(side=tk.RIGHT)

        # 1. Lista de series descargadas
        series_frame = ttk.Frame(card, style="Card.TFrame")
        series_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 6))

        self.listbox_lib_series = tk.Listbox(
            series_frame, font=("Segoe UI", 9, "bold"), width=35, height=4,
            bg=self.bg_base, fg=self.fg_color,
            selectbackground=self.accent_color, selectforeground=self.accent_fg,
            activestyle="none", relief="flat", highlightthickness=1,
            highlightbackground=self.card_border
        )
        self.listbox_lib_series.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.listbox_lib_series.bind("<<ListboxSelect>>", self.on_select_library_series)

        s_scroll = ttk.Scrollbar(series_frame, orient="vertical", command=self.listbox_lib_series.yview)
        s_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.listbox_lib_series.config(yscrollcommand=s_scroll.set)

        # 2. Lista de episodios de la serie seleccionada
        self._bind_i18n(
            ttk.Label(card, text=self._t("lib_eps_hint"), style="CardSub.TLabel"),
            "lib_eps_hint",
        ).pack(anchor="w", pady=(0, 3))

        eps_frame = ttk.Frame(card, style="Card.TFrame")
        eps_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 8))

        self.listbox_lib_eps = tk.Listbox(
            eps_frame, font=("Consolas", 9), width=35, height=5,
            bg=self.bg_base, fg=self.fg_color,
            selectbackground=self.accent_color, selectforeground=self.bg_base,
            activestyle="none", relief="flat", highlightthickness=1,
            highlightbackground=self.card_border
        )
        self.listbox_lib_eps.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.listbox_lib_eps.bind("<Double-Button-1>", lambda e: self.play_selected_library_episode())

        e_scroll = ttk.Scrollbar(eps_frame, orient="vertical", command=self.listbox_lib_eps.yview)
        e_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.listbox_lib_eps.config(yscrollcommand=e_scroll.set)

        # 3. Controles de Reproducción y Estado Visto
        lib_btns = ttk.Frame(card, style="Card.TFrame")
        lib_btns.pack(fill=tk.X, side=tk.BOTTOM)

        self._bind_i18n(
            ttk.Button(
                lib_btns, text=self._t("btn_play"), width=12,
                style="Action.TButton", command=self.play_selected_library_episode
            ),
            "btn_play",
        ).pack(side=tk.LEFT, padx=(0, 4))

        self._bind_i18n(
            ttk.Button(
                lib_btns, text=self._t("btn_next"), width=12,
                style="TButton", command=self.play_next_unwatched_episode
            ),
            "btn_next",
        ).pack(side=tk.LEFT, padx=(0, 4))

        self._bind_i18n(
            ttk.Button(
                lib_btns, text=self._t("btn_watched"), width=9,
                style="Secondary.TButton", command=self.toggle_selected_episode_watched
            ),
            "btn_watched",
        ).pack(side=tk.LEFT, padx=(0, 4))

        self._bind_i18n(
            ttk.Button(
                lib_btns, text=self._t("btn_series_folder"), width=10,
                style="Secondary.TButton", command=self.open_selected_series_folder
            ),
            "btn_series_folder",
        ).pack(side=tk.LEFT)

    def _build_agent_tab(self, parent):
        outer = tk.Frame(parent, bg=self.card_border, padx=1, pady=1)
        outer.pack(fill=tk.BOTH, expand=True)

        card = ttk.Frame(outer, style="Card.TFrame", padding=12)
        card.pack(fill=tk.BOTH, expand=True)

        # 1. Cabecera y Métricas del Agente Entrenado
        self._bind_i18n(
            ttk.Label(card, text=self._t("agent_title"), style="Header.TLabel"),
            "agent_title",
        ).pack(anchor="w", pady=(0, 4))

        stats_box = ttk.Frame(card, style="Inner.TFrame", padding=8)
        stats_box.pack(fill=tk.X, pady=(0, 8))

        self.lbl_agent_stats = ttk.Label(
            stats_box,
            text="Escaneando tu carpeta de descargas...",
            style="Inner.TLabel", font=("Segoe UI", 9, "bold"), wraplength=420
        )
        self.lbl_agent_stats.pack(anchor="w", pady=(0, 2))

        self.lbl_agent_sub = ttk.Label(
            stats_box,
            text="Verifica integridad MP4, capítulos faltantes en JKAnime/TioAnime/AnimeFLV y recomienda series según tus gustos.",
            style="InnerSub.TLabel", wraplength=420
        )
        self.lbl_agent_sub.pack(anchor="w")

        # 2. Botones de Acción Directa del Agente
        self._bind_i18n(
            ttk.Label(card, text=self._t("agent_actions_lbl"), style="CardSub.TLabel"),
            "agent_actions_lbl",
        ).pack(anchor="w", pady=(0, 4))

        actions_row = ttk.Frame(card, style="Card.TFrame")
        actions_row.pack(fill=tk.X, pady=(0, 6))

        self._bind_i18n(
            ttk.Button(
                actions_row, text=self._t("btn_agent_organize"), width=19,
                style="Action.TButton", command=self.run_agent_organize
            ),
            "btn_agent_organize",
        ).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))

        self._bind_i18n(
            ttk.Button(
                actions_row, text=self._t("btn_check_missing"), width=13,
                style="Pending.TButton", command=lambda: self.run_startup_inspection(prompt_user=True, show_if_complete=True)
            ),
            "btn_check_missing",
        ).pack(side=tk.LEFT, padx=(0, 4))

        self._bind_i18n(
            ttk.Button(
                actions_row, text=self._t("btn_agent_recommend"), width=13,
                style="Secondary.TButton", command=self.run_agent_recommendations
            ),
            "btn_agent_recommend",
        ).pack(side=tk.LEFT)

        # Botón para descargar capítulos pendientes detectados por el Agente
        self.btn_agent_pending = ttk.Button(
            card, text="📥 Completar Capítulos Pendientes (0 detectados)",
            style="Pending.TButton", command=self.start_pending_downloads, state="disabled"
        )
        self.btn_agent_pending.pack(fill=tk.X, pady=(0, 8))

        # 3. Asistente Conversacional del Agente
        self._bind_i18n(
            ttk.Label(card, text=self._t("agent_ask_lbl"), style="Header.TLabel"),
            "agent_ask_lbl",
        ).pack(anchor="w", pady=(0, 4))

        ask_row = ttk.Frame(card, style="Card.TFrame")
        ask_row.pack(fill=tk.X, pady=(0, 6))

        self.entry_agent_ask = tk.Entry(
            ask_row, font=("Segoe UI", 9), width=25, bg=self.bg_base, fg=self.fg_color,
            insertbackground=self.fg_color, relief="flat",
            highlightthickness=1, highlightbackground=self.card_border,
            highlightcolor=self.accent_color
        )
        self.entry_agent_ask.insert(0, "¿Qué animes me recomiendas?")
        self.entry_agent_ask.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=4, padx=(0, 6))
        self.entry_agent_ask.bind("<Return>", lambda e: self.ask_agent())

        self._bind_i18n(
            ttk.Button(ask_row, text=self._t("btn_ask"), width=10, command=self.ask_agent),
            "btn_ask",
        ).pack(side=tk.RIGHT)

        chips_row = ttk.Frame(card, style="Card.TFrame")
        chips_row.pack(fill=tk.X, pady=(0, 6))
        for prompt_chip in ["Recomienda animes", "Buscar todo de Overlord", "¿Qué animes tengo?"]:
            ttk.Button(
                chips_row, text=prompt_chip, width=len(prompt_chip) + 1, style="Chip.TButton",
                command=lambda p=prompt_chip: self._run_quick_agent_prompt(p)
            ).pack(side=tk.LEFT, padx=2)

        self.agent_reply_text = tk.Text(
            card, width=38, height=4, font=("Segoe UI", 9),
            bg=self.bg_base, fg=self.success_color,
            relief="flat", highlightthickness=1, highlightbackground=self.card_border,
            wrap="word", padx=8, pady=6
        )
        self.agent_reply_text.pack(fill=tk.BOTH, expand=True)

    def _build_settings_tab(self, parent, user_cfg):
        """Pestaña '⚙️ Ajustes' para idioma en vivo, apariencia, descargas, seguridad y mantenimiento."""
        outer = tk.Frame(parent, bg=self.card_border, padx=1, pady=1)
        outer.pack(fill=tk.BOTH, expand=True)

        card = ttk.Frame(outer, style="Card.TFrame", padding=(10, 6))
        card.pack(fill=tk.BOTH, expand=True)

        self._bind_i18n(
            ttk.Label(card, text=self._t("settings_title"), style="Header.TLabel"),
            "settings_title",
        ).pack(anchor="w", pady=(0, 4))

        # --- SECCIÓN 1: IDIOMA Y APARIENCIA ---
        sec1 = ttk.Frame(card, style="Inner.TFrame", padding=(7, 4))
        sec1.pack(fill=tk.X, pady=(0, 4))

        self._bind_i18n(
            ttk.Label(sec1, text=self._t("sec_lang_theme"), style="Inner.TLabel", font=("Segoe UI", 9, "bold")),
            "sec_lang_theme",
        ).pack(anchor="w", pady=(0, 2))

        lang_row = ttk.Frame(sec1, style="Inner.TFrame")
        lang_row.pack(fill=tk.X, pady=(0, 3))

        self._bind_i18n(
            ttk.Label(lang_row, text=self._t("lbl_language"), style="Inner.TLabel"),
            "lbl_language",
        ).pack(side=tk.LEFT, padx=(0, 6))

        self.combo_language = ttk.Combobox(
            lang_row,
            values=get_language_labels(),
            font=("Segoe UI", 9, "bold"),
            state="readonly",
            width=18,
        )
        self.combo_language.set(get_language_label(self.current_lang))
        self.combo_language.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.combo_language.bind("<<ComboboxSelected>>", self.on_language_selected)

        theme_row = ttk.Frame(sec1, style="Inner.TFrame")
        theme_row.pack(fill=tk.X)

        self._bind_i18n(
            ttk.Label(theme_row, text=self._t("lbl_theme"), style="Inner.TLabel"),
            "lbl_theme",
        ).pack(side=tk.LEFT, padx=(0, 6))

        self.combo_theme_settings = ttk.Combobox(
            theme_row,
            values=get_theme_names(),
            font=("Segoe UI", 8, "bold"),
            state="readonly",
            width=16,
        )
        self.combo_theme_settings.set(self.current_theme_name)
        self.combo_theme_settings.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))
        self.combo_theme_settings.bind("<<ComboboxSelected>>", self.on_theme_selected_settings)

        self._bind_i18n(
            ttk.Button(
                theme_row, text=self._t("btn_pick_accent"), width=13,
                style="Secondary.TButton", command=self.pick_custom_accent
            ),
            "btn_pick_accent",
        ).pack(side=tk.LEFT, padx=(0, 3))

        self._bind_i18n(
            ttk.Button(
                theme_row, text=self._t("btn_reset_accent"), width=11,
                style="Chip.TButton", command=self.reset_custom_accent
            ),
            "btn_reset_accent",
        ).pack(side=tk.LEFT)

        # --- SECCIÓN 2: DESCARGAS Y AUTOMATIZACIÓN ---
        sec2 = ttk.Frame(card, style="Inner.TFrame", padding=(7, 4))
        sec2.pack(fill=tk.X, pady=(0, 4))

        self._bind_i18n(
            ttk.Label(sec2, text=self._t("sec_downloads"), style="Inner.TLabel", font=("Segoe UI", 9, "bold")),
            "sec_downloads",
        ).pack(anchor="w", pady=(0, 2))

        par_row = ttk.Frame(sec2, style="Inner.TFrame")
        par_row.pack(fill=tk.X, pady=(0, 2))

        self._bind_i18n(
            ttk.Label(par_row, text=self._t("lbl_cfg_parallel"), style="Inner.TLabel"),
            "lbl_cfg_parallel",
        ).pack(side=tk.LEFT, padx=(0, 6))

        self.spin_parallel_settings = tk.Spinbox(
            par_row, from_=1, to=4, font=("Segoe UI", 9, "bold"), width=4,
            bg=self.bg_base, fg=self.accent_color, buttonbackground=self.card_alt,
            relief="flat", highlightthickness=1, highlightbackground=self.card_border,
            command=self._sync_parallel_from_settings
        )
        self.spin_parallel_settings.delete(0, tk.END)
        self.spin_parallel_settings.insert(0, str(user_cfg.get("parallel_downloads", 2)))
        self.spin_parallel_settings.pack(side=tk.LEFT, ipady=1)

        self._bind_i18n(
            ttk.Checkbutton(
                sec2, text=self._t("chk_cfg_covers"),
                variable=self.var_download_covers, command=self._save_current_settings
            ),
            "chk_cfg_covers",
        ).pack(anchor="w", pady=(0, 1))

        self._bind_i18n(
            ttk.Checkbutton(
                sec2, text=self._t("chk_cfg_startup"),
                variable=self.var_auto_check_missing, command=self._save_current_settings
            ),
            "chk_cfg_startup",
        ).pack(anchor="w", pady=(0, 1))

        self._bind_i18n(
            ttk.Checkbutton(
                sec2, text=self._t("chk_cfg_sep_genre"),
                variable=self.var_separate_by_genre, command=self._save_current_settings
            ),
            "chk_cfg_sep_genre",
        ).pack(anchor="w")

        # --- SECCIÓN 3: SEGURIDAD Y ALMACENAMIENTO MULTI-DISCO ---
        sec3 = ttk.Frame(card, style="Inner.TFrame", padding=(7, 4))
        sec3.pack(fill=tk.X, pady=(0, 4))

        self._bind_i18n(
            ttk.Label(sec3, text=self._t("sec_security"), style="Inner.TLabel", font=("Segoe UI", 9, "bold")),
            "sec_security",
        ).pack(anchor="w", pady=(0, 2))

        self._bind_i18n(
            ttk.Checkbutton(
                sec3, text=self._t("chk_cfg_strict_mp4"),
                variable=self.var_strict_mp4_security, command=self._save_current_settings
            ),
            "chk_cfg_strict_mp4",
        ).pack(anchor="w", pady=(0, 1))

        self._bind_i18n(
            ttk.Checkbutton(
                sec3, text=self._t("chk_auto_switch_storage"),
                variable=self.var_auto_switch_storage, command=self._save_current_settings
            ),
            "chk_auto_switch_storage",
        ).pack(anchor="w", pady=(0, 2))

        limits_row = ttk.Frame(sec3, style="Inner.TFrame")
        limits_row.pack(fill=tk.X, pady=(0, 3))

        self._bind_i18n(
            ttk.Label(limits_row, text=self._t("lbl_max_gb"), style="InnerSub.TLabel"),
            "lbl_max_gb",
        ).pack(side=tk.LEFT, padx=(0, 4))

        self.spin_max_gb = tk.Spinbox(
            limits_row, from_=1, to=16, textvariable=self.var_max_video_gb,
            font=("Segoe UI", 8, "bold"), width=4,
            bg=self.bg_base, fg=self.fg_color, buttonbackground=self.card_alt,
            relief="flat", highlightthickness=1, highlightbackground=self.card_border,
        )
        self.spin_max_gb.pack(side=tk.LEFT, ipady=1, padx=(0, 10))

        self._bind_i18n(
            ttk.Label(limits_row, text=self._t("lbl_min_disk"), style="InnerSub.TLabel"),
            "lbl_min_disk",
        ).pack(side=tk.LEFT, padx=(0, 4))

        self.spin_min_disk = tk.Spinbox(
            limits_row, from_=64, to=4096, increment=64, textvariable=self.var_min_free_disk_mb,
            font=("Segoe UI", 8, "bold"), width=5,
            bg=self.bg_base, fg=self.fg_color, buttonbackground=self.card_alt,
            relief="flat", highlightthickness=1, highlightbackground=self.card_border,
        )
        self.spin_min_disk.pack(side=tk.LEFT, ipady=1)

        storage_row = ttk.Frame(sec3, style="Inner.TFrame")
        storage_row.pack(fill=tk.X)

        self.lbl_storage_summary = ttk.Label(
            storage_row, text="", style="InnerSub.TLabel"
        )
        self.lbl_storage_summary.pack(side=tk.LEFT, fill=tk.X, expand=True)

        self._bind_i18n(
            ttk.Button(
                storage_row, text=self._t("btn_manage_storage"), width=16,
                style="TButton", command=self.open_storage_manager_dialog
            ),
            "btn_manage_storage",
        ).pack(side=tk.RIGHT)
        self._refresh_storage_summary_label()

        # --- BOTONES DE ACCIÓN ---
        btns_row = ttk.Frame(card, style="Card.TFrame")
        btns_row.pack(fill=tk.X, side=tk.BOTTOM, pady=(4, 0))

        self._bind_i18n(
            ttk.Button(
                btns_row, text=self._t("btn_save_settings"), width=18,
                style="Action.TButton", command=self.apply_and_save_all_settings
            ),
            "btn_save_settings",
        ).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))

        self._bind_i18n(
            ttk.Button(
                btns_row, text=self._t("btn_reset_settings"), width=15,
                style="Secondary.TButton", command=self.reset_all_settings
            ),
            "btn_reset_settings",
        ).pack(side=tk.LEFT, padx=(0, 4))

        self._bind_i18n(
            ttk.Button(
                btns_row, text=self._t("btn_clear_watched"), width=13,
                style="Pending.TButton", command=self.clear_watched_from_settings
            ),
            "btn_clear_watched",
        ).pack(side=tk.LEFT)

    def _build_right_panel(self, parent):
        # 1. Tarjeta de Barras de Progreso Individuales por Descarga
        status_outer = tk.Frame(parent, bg=self.card_border, padx=1, pady=1)
        status_outer.pack(fill=tk.X, pady=(0, 8))

        status_card = ttk.Frame(status_outer, style="Card.TFrame", padding=10)
        status_card.pack(fill=tk.X)

        top_status_row = ttk.Frame(status_card, style="Card.TFrame")
        top_status_row.pack(fill=tk.X, pady=(0, 4))

        self._bind_i18n(
            ttk.Label(top_status_row, text=self._t("right_active_title"), style="Header.TLabel"),
            "right_active_title",
        ).pack(side=tk.LEFT)
        self.lbl_pct_badge = ttk.Label(top_status_row, text="0 activas", style="Card.TLabel", font=("Segoe UI", 8, "bold"))
        self.lbl_pct_badge.pack(side=tk.RIGHT)

        self.status_overall = ttk.Label(
            status_card, text=self._t("status_ready"),
            style="Card.TLabel", font=("Segoe UI", 9, "bold"), wraplength=420
        )
        self.status_overall.pack(anchor="w", pady=(0, 6))

        # Contenedor dinámico donde cada descarga tiene su propia barra de progreso individual
        self.slots_container = ttk.Frame(status_card, style="Card.TFrame")
        self.slots_container.pack(fill=tk.X, pady=(0, 6))

        self.lbl_no_active_downloads = self._bind_i18n(
            ttk.Label(
                self.slots_container,
                text=self._t("no_active_downloads"),
                style="CardSub.TLabel", wraplength=420
            ),
            "no_active_downloads",
        )
        self.lbl_no_active_downloads.pack(anchor="w", pady=4)

        ctrl_btns_row = ttk.Frame(status_card, style="Card.TFrame")
        ctrl_btns_row.pack(fill=tk.X)

        self.btn_stop_global = self._bind_i18n(
            ttk.Button(
                ctrl_btns_row, text=self._t("btn_cancel_downloads"),
                style="Stop.TButton", command=self.stop_download, state="disabled"
            ),
            "btn_cancel_downloads",
        )
        self.btn_stop_global.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))

        self.btn_quick_pending = ttk.Button(
            ctrl_btns_row, text="📥 Pendientes (0)",
            style="Pending.TButton", command=self.start_pending_downloads, state="disabled"
        )
        self.btn_quick_pending.pack(side=tk.RIGHT)

        # 2. Tarjeta de Consola de Actividad en Tiempo Real
        log_outer = tk.Frame(parent, bg=self.card_border, padx=1, pady=1)
        log_outer.pack(fill=tk.BOTH, expand=True)

        log_card = ttk.Frame(log_outer, style="Card.TFrame", padding=10)
        log_card.pack(fill=tk.BOTH, expand=True)

        log_header = ttk.Frame(log_card, style="Card.TFrame")
        log_header.pack(fill=tk.X, pady=(0, 5))

        self._bind_i18n(
            ttk.Label(log_header, text=self._t("log_title"), style="Header.TLabel"),
            "log_title",
        ).pack(side=tk.LEFT)

        ttk.Button(log_header, text="🗑", width=3, style="Chip.TButton", command=self.clear_logs).pack(side=tk.RIGHT, padx=(2, 0))
        ttk.Button(log_header, text="📋", width=3, style="Chip.TButton", command=self.copy_logs).pack(side=tk.RIGHT, padx=(2, 0))
        ttk.Button(log_header, text="⚠/🛡", width=5, style="Chip.TButton", command=lambda: self.set_log_filter("alerts")).pack(side=tk.RIGHT, padx=(2, 0))
        ttk.Button(log_header, text="✔", width=3, style="Chip.TButton", command=lambda: self.set_log_filter("success")).pack(side=tk.RIGHT, padx=(2, 0))
        self._bind_i18n(
            ttk.Button(log_header, text=self._t("log_all"), width=6, style="Chip.TButton", command=lambda: self.set_log_filter("all")),
            "log_all",
        ).pack(side=tk.RIGHT, padx=(2, 0))

        log_body = ttk.Frame(log_card, style="Card.TFrame")
        log_body.pack(fill=tk.BOTH, expand=True)

        self.log_text = tk.Text(
            log_body, width=42, height=7, font=("Consolas", 9),
            bg=self.bg_base, fg=self.fg_color,
            relief="flat", highlightthickness=1, highlightbackground=self.card_border,
            wrap="word", padx=8, pady=6
        )
        self.log_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # Etiquetas de color para los logs
        self.log_text.tag_configure("success", foreground=self.success_color)
        self.log_text.tag_configure("error", foreground=self.danger_color)
        self.log_text.tag_configure("warn", foreground=self.warning_color)
        self.log_text.tag_configure("accent", foreground=self.accent_color)
        self.log_text.tag_configure("muted", foreground=self.fg_muted)

        log_scroll = ttk.Scrollbar(log_body, orient="vertical", command=self.log_text.yview)
        log_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.log_text.config(yscrollcommand=log_scroll.set)

    # =========================================================================
    # PERSISTENCIA DE CONFIGURACIÓN Y PESTAÑA 'MI BIBLIOTECA'
    # =========================================================================
    def _get_parallel_workers(self):
        try:
            val = int(self.spin_parallel.get())
            return max(1, min(4, val))
        except ValueError:
            return 2

    def _sync_parallel_from_top(self):
        val = str(self._get_parallel_workers())
        if hasattr(self, "spin_parallel_settings") and self.spin_parallel_settings.get() != val:
            self.spin_parallel_settings.delete(0, tk.END)
            self.spin_parallel_settings.insert(0, val)
        self._save_current_settings()

    def _sync_parallel_from_settings(self):
        try:
            val = str(max(1, min(4, int(self.spin_parallel_settings.get()))))
        except ValueError:
            val = "2"
        if hasattr(self, "spin_parallel") and self.spin_parallel.get() != val:
            self.spin_parallel.delete(0, tk.END)
            self.spin_parallel.insert(0, val)
        self._save_current_settings()

    def _get_parsed_security_limits(self):
        try:
            max_gb = max(1, min(16, int(float(self.var_max_video_gb.get()))))
        except (ValueError, TypeError):
            max_gb = 4
        try:
            min_mb = max(64, min(4096, int(float(self.var_min_free_disk_mb.get()))))
        except (ValueError, TypeError):
            min_mb = 256
        return max_gb, min_mb

    def _save_current_settings(self):
        dest = self.folder_var.get().strip() or self.destination_dir
        max_gb, min_mb = self._get_parsed_security_limits()
        self.agent.update_user_config(
            destination_dir=dest,
            parallel_downloads=self._get_parallel_workers(),
            all_seasons=self.var_all_seasons.get(),
            include_movies=self.var_include_movies.get(),
            skip_existing=self.var_agent_skip_existing.get(),
            theme=self.current_theme_name,
            custom_accent=self.custom_accent,
            language=self.current_lang,
            download_covers=self.var_download_covers.get(),
            auto_check_missing=self.var_auto_check_missing.get(),
            separate_by_genre=self.var_separate_by_genre.get(),
            strict_mp4_security=self.var_strict_mp4_security.get(),
            auto_switch_storage=self.var_auto_switch_storage.get(),
            max_video_gb=max_gb,
            min_free_disk_mb=min_mb,
        )

    def apply_and_save_all_settings(self):
        """Aplica límites de seguridad/almacenamiento y guarda toda la configuración."""
        max_gb, min_mb = self._get_parsed_security_limits()
        self.var_max_video_gb.set(str(max_gb))
        self.var_min_free_disk_mb.set(str(min_mb))
        configure_security_limits(max_video_gb=max_gb, min_free_disk_mb=min_mb)
        self._sync_parallel_from_settings()
        self.log(
            f"⚙️ [Ajustes] Configuración guardada (Idioma: {self.current_lang.upper()} | "
            f"Máx archivo: {max_gb} GB | Reserva disco: {min_mb} MB | MP4 estricto: {self.var_strict_mp4_security.get()})"
        )
        self.show_toast(self._t("toast_settings_saved"), level="success")

    def reset_all_settings(self, confirm=True):
        """Restaura todas las opciones a los valores predeterminados recomendados."""
        if confirm and not messagebox.askyesno(
            self._t("btn_reset_settings"),
            "¿Restaurar idioma, tema, descargas y seguridad a sus valores por defecto?\n"
            "(Tus archivos descargados NO serán eliminados.)",
            parent=self.root,
        ):
            return

        defaults = self.agent.reset_user_config()
        self.destination_dir = os.path.abspath(defaults["destination_dir"])
        self.folder_var.set(self.destination_dir)
        self.var_all_seasons.set(defaults["all_seasons"])
        self.var_include_movies.set(defaults["include_movies"])
        self.var_agent_skip_existing.set(defaults["skip_existing"])
        self.var_download_covers.set(defaults["download_covers"])
        self.var_auto_check_missing.set(defaults["auto_check_missing"])
        self.var_separate_by_genre.set(defaults["separate_by_genre"])
        self.var_strict_mp4_security.set(defaults["strict_mp4_security"])
        self.var_auto_switch_storage.set(defaults["auto_switch_storage"])
        self.var_max_video_gb.set(str(defaults["max_video_gb"]))
        self.var_min_free_disk_mb.set(str(defaults["min_free_disk_mb"]))

        for spin in (self.spin_parallel, getattr(self, "spin_parallel_settings", None)):
            if spin:
                spin.delete(0, tk.END)
                spin.insert(0, str(defaults["parallel_downloads"]))

        configure_security_limits(
            max_video_gb=defaults["max_video_gb"],
            min_free_disk_mb=defaults["min_free_disk_mb"],
        )
        self.apply_theme(defaults["theme"], custom_accent=None, save=False, notify=False)
        self.apply_language(defaults["language"], save=False, notify=False)
        self._save_current_settings()
        self._refresh_storage_summary_label()
        self.log("↺ [Ajustes] Configuración restablecida a valores predeterminados.")
        self.show_toast(self._t("toast_settings_reset"), level="info")

    def _refresh_storage_summary_label(self):
        if not hasattr(self, "lbl_storage_summary"):
            return
        dest = self.folder_var.get().strip() or self.destination_dir
        devices = self.agent.get_storage_devices_status(primary_dir=dest)
        extra_cnt = max(0, len(devices) - 1)
        online_cnt = sum(1 for d in devices if d["connected"])
        offline_cnt = len(devices) - online_cnt
        off_note = f" ({offline_cnt} offline)" if offline_cnt else ""
        self.lbl_storage_summary.config(
            text=f"💾 {len(devices)} disco(s) ({extra_cnt} extra{off_note}) • Anti-duplicados"
        )

    def open_storage_manager_dialog(self):
        """Abre el gestor visual de memorias USB y discos vinculados para descargas sin duplicados."""
        win = tk.Toplevel(self.root)
        win.title(self._t("storage_modal_title"))
        win.configure(bg=self.bg_color)
        win.geometry("690x490")
        win.minsize(620, 440)
        win.transient(self.root)
        win.grab_set()

        container = ttk.Frame(win, padding=12)
        container.pack(fill=tk.BOTH, expand=True)

        ttk.Label(container, text=self._t("storage_modal_title"), style="Header.TLabel").pack(anchor="w", pady=(0, 6))

        # --- SECCIÓN 1: DISPOSITIVOS VINCULADOS ---
        ttk.Label(container, text=self._t("storage_linked_hdr"), style="CardSub.TLabel").pack(anchor="w", pady=(0, 3))

        linked_frame = ttk.Frame(container)
        linked_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 6))

        lb_linked = tk.Listbox(
            linked_frame, font=("Consolas", 9), height=6,
            bg=self.bg_base, fg=self.fg_color,
            selectbackground=self.accent_color, selectforeground=self.accent_fg,
            activestyle="none", relief="flat", highlightthickness=1, highlightbackground=self.card_border
        )
        lb_linked.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sc_linked = ttk.Scrollbar(linked_frame, orient="vertical", command=lb_linked.yview)
        sc_linked.pack(side=tk.RIGHT, fill=tk.Y)
        lb_linked.config(yscrollcommand=sc_linked.set)

        state = {"devices": [], "drives": []}

        def _reload_lists():
            dest = self.folder_var.get().strip() or self.destination_dir
            state["devices"] = self.agent.get_storage_devices_status(primary_dir=dest)
            lb_linked.delete(0, tk.END)
            for dev in state["devices"]:
                role = "⭐ ACTIVO   " if dev["is_primary"] else "💾 VINCULADO"
                conn = "🟢 Conectado" if dev["connected"] else "⚪ Desconectado (Indexado)"
                space = f"{dev['free_gb']:.1f}/{dev['total_gb']:.1f} GB libres" if dev["free_gb"] is not None else "Offline"
                lb_linked.insert(
                    tk.END,
                    f" [{role}] {conn} | {dev['path']} | {space} | {dev['franchises_count']} series ({dev['episodes_count']} caps)"
                )

            state["drives"] = self.agent.detect_system_drives()
            lb_drives.delete(0, tk.END)
            for drv in state["drives"]:
                icon = "🔌 [USB]" if drv["is_removable"] else "🖴 [DISCO]"
                lb_drives.insert(
                    tk.END,
                    f" {icon} {drv['root']} ({drv['label']}) — {drv['drive_type']} — {drv['free_gb']:.1f} / {drv['total_gb']:.1f} GB libres"
                )
            self._refresh_storage_summary_label()

        def _link_folder():
            chosen = filedialog.askdirectory(
                title="Selecciona una memoria USB, disco externo o carpeta para vincular",
                parent=win,
            )
            if not chosen:
                return
            try:
                safe_p = self.agent.add_linked_storage_dir(chosen, log_callback=self.log)
            except SecurityError as exc:
                messagebox.showerror("🛡️ Carpeta no permitida", str(exc), parent=win)
                return
            _reload_lists()
            self._refresh_agent_stats_ui()
            self.refresh_library_tab()
            self.log(f"💾 [Multi-Disco] Dispositivo vinculado: {safe_p}")
            self.show_toast(self._t("toast_storage_linked"), level="success")

        def _set_active():
            sel = lb_linked.curselection()
            if not sel or sel[0] >= len(state["devices"]):
                return
            dev = state["devices"][sel[0]]
            if not dev["connected"]:
                messagebox.showwarning(
                    "Dispositivo desconectado",
                    f"Conecta primero '{dev['path']}' para usarlo como destino activo de descarga.",
                    parent=win,
                )
                return
            prev_dest = self.folder_var.get().strip() or self.destination_dir
            if os.path.normcase(os.path.abspath(prev_dest)) != os.path.normcase(os.path.abspath(dev["path"])):
                try:
                    self.agent.add_linked_storage_dir(prev_dest, log_callback=self.log)
                except SecurityError:
                    pass
            self.destination_dir = dev["path"]
            self.folder_var.set(self.destination_dir)
            self._save_current_settings()
            _reload_lists()
            self._refresh_agent_stats_ui()
            self.refresh_library_tab()
            self.log(f"⭐ [Multi-Disco] Nuevo destino activo: {self.destination_dir} (anterior sigue vinculado sin duplicados)")
            self.show_toast(self._t("toast_storage_active"), level="success")

        def _unlink():
            sel = lb_linked.curselection()
            if not sel or sel[0] >= len(state["devices"]):
                return
            dev = state["devices"][sel[0]]
            if dev["is_primary"]:
                messagebox.showinfo(
                    "Destino Activo",
                    "No puedes desvincular la carpeta destino activa. Cambia primero el destino activo a otro dispositivo.",
                    parent=win,
                )
                return
            self.agent.remove_linked_storage_dir(dev["path"])
            _reload_lists()
            self._refresh_agent_stats_ui()
            self.refresh_library_tab()
            self.log(f"🗑 [Multi-Disco] Dispositivo desvinculado: {dev['path']}")
            self.show_toast(self._t("toast_storage_unlinked"), level="info")

        def _scan_all():
            dest = self.folder_var.get().strip() or self.destination_dir
            summary = self.agent.index_all_linked_storages(primary_dir=dest, log_callback=self.log)
            _reload_lists()
            self._refresh_agent_stats_ui()
            self.refresh_library_tab()
            self.log(
                f"🔄 [Multi-Disco] Sincronización completa: {summary['connected']} conectado(s), "
                f"{summary['offline']} offline, {summary['total_franchises']} serie(s) y {summary['total_episodes']} cap(s) protegidos contra duplicados."
            )
            self.show_toast(self._t("toast_storage_synced"), level="success")

        def _link_detected_drive():
            sel = lb_drives.curselection()
            if not sel or sel[0] >= len(state["drives"]):
                return
            drv = state["drives"][sel[0]]
            target_dir = os.path.join(drv["root"], "Series_Descargas")
            try:
                safe_p = self.agent.add_linked_storage_dir(target_dir, log_callback=self.log)
            except SecurityError as exc:
                messagebox.showerror("🛡️ Ruta no permitida", str(exc), parent=win)
                return
            _reload_lists()
            self._refresh_agent_stats_ui()
            self.refresh_library_tab()
            self.log(f"🔗 [Multi-Disco] Unidad '{drv['root']}' vinculada en: {safe_p}")
            self.show_toast(self._t("toast_storage_linked"), level="success")

        linked_btns = ttk.Frame(container)
        linked_btns.pack(fill=tk.X, pady=(0, 10))

        ttk.Button(linked_btns, text=self._t("btn_link_folder"), style="Action.TButton", command=_link_folder).pack(side=tk.LEFT, padx=(0, 4))
        ttk.Button(linked_btns, text=self._t("btn_set_active_storage"), style="TButton", command=_set_active).pack(side=tk.LEFT, padx=(0, 4))
        ttk.Button(linked_btns, text=self._t("btn_scan_storages"), style="Secondary.TButton", command=_scan_all).pack(side=tk.LEFT, padx=(0, 4))
        ttk.Button(linked_btns, text=self._t("btn_unlink_storage"), style="Stop.TButton", command=_unlink).pack(side=tk.RIGHT)

        # --- SECCIÓN 2: UNIDADES / MEMORIAS USB DETECTADAS ---
        ttk.Label(container, text=self._t("storage_detected_hdr"), style="CardSub.TLabel").pack(anchor="w", pady=(0, 3))

        drives_frame = ttk.Frame(container)
        drives_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 6))

        lb_drives = tk.Listbox(
            drives_frame, font=("Consolas", 9), height=5,
            bg=self.bg_base, fg=self.fg_color,
            selectbackground=self.accent_color, selectforeground=self.accent_fg,
            activestyle="none", relief="flat", highlightthickness=1, highlightbackground=self.card_border
        )
        lb_drives.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sc_drives = ttk.Scrollbar(drives_frame, orient="vertical", command=lb_drives.yview)
        sc_drives.pack(side=tk.RIGHT, fill=tk.Y)
        lb_drives.config(yscrollcommand=sc_drives.set)

        drives_btns = ttk.Frame(container)
        drives_btns.pack(fill=tk.X)

        ttk.Button(drives_btns, text=self._t("btn_link_drive"), style="Action.TButton", command=_link_detected_drive).pack(side=tk.LEFT, padx=(0, 4))
        ttk.Button(drives_btns, text=self._t("btn_detect_drives"), style="Secondary.TButton", command=_reload_lists).pack(side=tk.LEFT)
        ttk.Button(drives_btns, text="✕", width=4, style="Secondary.TButton", command=win.destroy).pack(side=tk.RIGHT)

        _reload_lists()

    def clear_watched_from_settings(self, confirm=True):
        """Limpia el historial de capítulos marcados como vistos."""
        if confirm and not messagebox.askyesno(
            self._t("btn_clear_watched"),
            "¿Seguro que deseas reiniciar todos los capítulos marcados como '✓ Visto'?",
            parent=self.root,
        ):
            return
        self.agent.clear_watched_history()
        self.refresh_library_tab()
        self.log("🧹 [Ajustes] Historial de capítulos vistos limpiado.")
        self.show_toast(self._t("toast_watched_cleared"), level="info")

    def refresh_library_tab(self, inventory=None):
        """Actualiza la pestaña '📺 Mi Biblioteca' con todas las series descargadas en todos los discos conectados."""
        dest = self.folder_var.get().strip() or self.destination_dir
        inv = inventory or self.agent.get_library_inventory(dest, include_linked=True)
        self.library_animes = inv["animes"]
        self._apply_library_filter()

    def _apply_library_filter(self):
        """Filtra la lista de series en Mi Biblioteca en tiempo real mientras escribes."""
        query = (self.lib_filter_var.get() if hasattr(self, "lib_filter_var") else "").strip().lower()
        self.listbox_lib_series.delete(0, tk.END)
        self.listbox_lib_eps.delete(0, tk.END)

        if not self.library_animes:
            self.filtered_library_animes = []
            self.listbox_lib_series.insert(tk.END, " (Tu biblioteca aún está vacía)")
            return

        if query:
            self.filtered_library_animes = [
                a for a in self.library_animes
                if query in a["franchise"].lower() or query in a.get("genre", "").lower()
            ]
        else:
            self.filtered_library_animes = list(self.library_animes)

        if not self.filtered_library_animes:
            self.listbox_lib_series.insert(tk.END, f" (Sin coincidencias para '{query}')")
            return

        for a_info in self.filtered_library_animes:
            fran = a_info["canonical_franchise"]
            total_eps = a_info["episode_count"]
            watched_cnt = 0
            for sf_name, sf_data in a_info["subfolders"].items():
                for ep_n in sf_data["episodes"]:
                    if self.agent.is_episode_watched(fran, sf_name, ep_n):
                        watched_cnt += 1
            storage_tag = ""
            s_roots = a_info.get("storage_roots")
            if s_roots and len(self.agent.get_linked_storage_dirs()) > 0:
                storage_tag = f" [{'+'.join(s_roots)}]"
            self.listbox_lib_series.insert(
                tk.END,
                f" [{a_info['genre']}]{storage_tag} {a_info['franchise']} — {total_eps} cap(s) [👁 {watched_cnt}/{total_eps}]"
            )

    def on_select_library_series(self, event=None):
        sel = self.listbox_lib_series.curselection()
        if not sel or not self.filtered_library_animes:
            return
        idx = sel[0]
        if idx >= len(self.filtered_library_animes):
            return

        self.selected_lib_anime = self.filtered_library_animes[idx]
        self._populate_library_episodes_list()

    def open_selected_series_folder(self):
        """Abre directamente en el Explorador la carpeta del anime seleccionado en Mi Biblioteca."""
        if not self.selected_lib_anime:
            self.show_toast("💡 Selecciona una serie en Mi Biblioteca primero.", level="warn")
            return
        fdir = self.selected_lib_anime.get("franchise_dir")
        if fdir and os.path.exists(fdir):
            if sys.platform == "win32":
                os.startfile(fdir)
            else:
                subprocess.Popen(["xdg-open", fdir])
            self.show_toast(f"📂 Abriendo carpeta de {self.selected_lib_anime['franchise']}", level="info")

    def _populate_library_episodes_list(self):
        self.listbox_lib_eps.delete(0, tk.END)
        self.selected_lib_episodes = []
        if not self.selected_lib_anime:
            return

        fran = self.selected_lib_anime["canonical_franchise"]
        for sf_name in sorted(self.selected_lib_anime["subfolders"].keys()):
            sf_data = self.selected_lib_anime["subfolders"][sf_name]
            ep_files = sf_data.get("episode_files", {})
            for ep_n in sf_data["episodes"]:
                fpath = ep_files.get(ep_n, "")
                watched = self.agent.is_episode_watched(fran, sf_name, ep_n)
                status_mark = "✓ VISTO    " if watched else "● PENDIENTE"
                self.selected_lib_episodes.append((sf_name, ep_n, fpath))
                self.listbox_lib_eps.insert(tk.END, f" [{status_mark}]  {sf_name} — Capítulo {ep_n:02d}")

    def play_selected_library_episode(self):
        sel = self.listbox_lib_eps.curselection()
        if not sel or not self.selected_lib_episodes or not self.selected_lib_anime:
            messagebox.showinfo("Seleccionar capítulo", "Selecciona un capítulo de la lista para reproducirlo.")
            return
        idx = sel[0]
        sf_name, ep_n, fpath = self.selected_lib_episodes[idx]
        self._launch_episode_file(sf_name, ep_n, fpath, idx)

    def play_next_unwatched_episode(self):
        if not self.selected_lib_anime or not self.selected_lib_episodes:
            messagebox.showinfo("Seleccionar serie", "Selecciona primero un anime en '📺 Mi Biblioteca'.")
            return
        fran = self.selected_lib_anime["canonical_franchise"]
        for idx, (sf_name, ep_n, fpath) in enumerate(self.selected_lib_episodes):
            if not self.agent.is_episode_watched(fran, sf_name, ep_n):
                self._launch_episode_file(sf_name, ep_n, fpath, idx)
                return
        messagebox.showinfo("¡Al día!", f"Ya has visto todos los capítulos descargados de '{fran}'.")

    def _launch_episode_file(self, sf_name, ep_n, fpath, list_idx):
        if not fpath or not os.path.exists(fpath):
            messagebox.showerror("Archivo no encontrado", "No se encontró el archivo de video en el disco.")
            return
        fran = self.selected_lib_anime["canonical_franchise"]
        self.agent.set_episode_watched(fran, sf_name, ep_n, watched=True)
        self.log(f"▶ Reproduciendo: {fran} ({sf_name}) - Cap {ep_n:02d}")
        if sys.platform == "win32":
            os.startfile(fpath)
        else:
            subprocess.Popen(["xdg-open", fpath])
        self._populate_library_episodes_list()
        self.listbox_lib_eps.selection_set(list_idx)

    def toggle_selected_episode_watched(self):
        sel = self.listbox_lib_eps.curselection()
        if not sel or not self.selected_lib_episodes or not self.selected_lib_anime:
            return
        idx = sel[0]
        sf_name, ep_n, _ = self.selected_lib_episodes[idx]
        fran = self.selected_lib_anime["canonical_franchise"]
        currently_watched = self.agent.is_episode_watched(fran, sf_name, ep_n)
        self.agent.set_episode_watched(fran, sf_name, ep_n, watched=not currently_watched)
        self._populate_library_episodes_list()
        self.listbox_lib_eps.selection_set(idx)

    # =========================================================================
    # ESCANEO DE CARPETA, VENTANA DE REVISIÓN Y DESCARGA DE FALTANTES
    # =========================================================================
    def run_startup_inspection(self, prompt_user=False, show_if_complete=False):
        dest = self.folder_var.get().strip() or self.destination_dir
        self.agent.index_all_linked_storages(primary_dir=dest)
        self._refresh_storage_summary_label()
        inv = self.agent.get_library_inventory(dest, include_linked=True)
        total_animes = inv["total_animes"]
        total_eps = inv["total_episodes"]

        self._refresh_agent_stats_ui(inv)
        self.refresh_library_tab(inv)

        self.log("=" * 48)
        self.log(f"📊 [Agente] Inventario en tu carpeta: {total_animes} anime(s) y {total_eps} capítulo(s) descargados.")
        if total_animes > 0:
            for a_info in inv["animes"]:
                subs_str = ", ".join(
                    f"{sf} ({len(sf_d['episodes'])} caps)" for sf, sf_d in a_info["subfolders"].items()
                )
                self.log(f"   • [{a_info['genre']}] {a_info['franchise']} ➔ {subs_str}")
            self.log("🔎 [Agente IA] Consultando JKAnime, TioAnime y AnimeFLV para verificar que no falte ningún capítulo...")
        else:
            self.log("💡 [Agente] Tu carpeta aún no tiene animes descargados. ¡Elige un género o busca un anime!")
        self.log("=" * 48)

        if total_animes == 0:
            self.agent_reply_text.delete("1.0", tk.END)
            self.agent_reply_text.insert(
                "1.0",
                "🤖 Actualmente tienes 0 animes en tu carpeta.\n"
                "Presiona '✨ Recomendar' para ver sugerencias o descarga por Género / Búsqueda."
            )
            if show_if_complete:
                messagebox.showinfo(
                    "🔍 Revisión de Capítulos",
                    "Tu carpeta de descargas aún no tiene animes guardados.\n\n"
                    "Descarga algún anime por Género o por Búsqueda y el Agente verificará todos sus episodios."
                )
            return

        def worker():
            _, pending_list, summary_msg = self.agent.check_missing_episodes(
                dest, self.service, log_callback=self.log
            )
            self.root.after(
                0,
                lambda: self._on_missing_episodes_checked(
                    inv, pending_list, summary_msg, prompt_user, show_if_complete
                )
            )

        threading.Thread(target=worker, daemon=True).start()

    def _on_missing_episodes_checked(self, inventory, pending_list, summary_msg, prompt_user, show_if_complete=False):
        self.pending_episodes_queue = pending_list
        total_missing = sum(len(x["missing_episodes"]) for x in pending_list)

        self.agent_reply_text.delete("1.0", tk.END)
        self.agent_reply_text.insert("1.0", summary_msg)

        if total_missing > 0:
            self.btn_agent_pending.config(
                text=f"📥 Completar Capítulos Pendientes ({total_missing} faltantes)",
                state="normal" if not self.is_downloading else "disabled"
            )
            self.btn_quick_pending.config(
                text=f"📥 Pendientes ({total_missing})",
                state="normal" if not self.is_downloading else "disabled"
            )
            if prompt_user and not self.is_downloading:
                self.open_missing_episodes_dialog(inventory, pending_list)
        else:
            self.btn_agent_pending.config(
                text="✔ Todos tus animes están completos (0 pendientes)",
                state="disabled"
            )
            self.btn_quick_pending.config(
                text="✔ Completos (0)",
                state="disabled"
            )
            if show_if_complete:
                anime_lines = "\n".join(
                    f"✔ [{a['genre']}] {a['franchise']} — {a['episode_count']} capítulo(s) verificados"
                    for a in inventory["animes"][:12]
                )
                messagebox.showinfo(
                    "✔ Revisión Completada — Todos los Capítulos Descargados",
                    f"El Agente IA revisó tus {inventory['total_animes']} anime(s) ({inventory['total_episodes']} capítulos) "
                    f"contra JKAnime, TioAnime y AnimeFLV:\n\n"
                    f"{anime_lines}\n\n"
                    f"🎉 ¡No te falta ningún capítulo! Todos están completos e íntegros."
                )

    def open_missing_episodes_dialog(self, inventory, pending_list):
        """
        Abre una ventana visual detallada que muestra exactamente qué capítulos faltan
        en cada anime/temporada y permite elegir cuáles descargar con el Agente IA.
        """
        dlg = tk.Toplevel(self.root)
        dlg.title("🔍 Revisión del Agente IA — Capítulos Faltantes Detectados")
        dlg.configure(bg=self.bg_color)
        dlg.geometry("680x460")
        dlg.minsize(580, 380)
        dlg.transient(self.root)
        dlg.grab_set()

        total_missing = sum(len(x["missing_episodes"]) for x in pending_list)

        container = ttk.Frame(dlg, padding=14)
        container.pack(fill=tk.BOTH, expand=True)

        ttk.Label(
            container,
            text=f"🤖 Capítulos Faltantes Detectados ({total_missing} capítulo(s) en {len(pending_list)} temporada(s))",
            style="Title.TLabel", font=("Segoe UI", 12, "bold")
        ).pack(anchor="w", pady=(0, 4))

        ttk.Label(
            container,
            text="El Agente IA revisó tu carpeta contra JKAnime, TioAnime y AnimeFLV. "
                 "Marca las series que deseas completar y el Agente buscará en todos los proveedores y servidores hasta descargarlos:",
            style="Sub.TLabel", wraplength=640
        ).pack(anchor="w", pady=(0, 10))

        # Lista con casillas para cada temporada incompleta
        list_outer = tk.Frame(container, bg=self.card_border, padx=1, pady=1)
        list_outer.pack(fill=tk.BOTH, expand=True, pady=(0, 10))

        canvas = tk.Canvas(list_outer, bg=self.card_color, highlightthickness=0)
        scrollbar = ttk.Scrollbar(list_outer, orient="vertical", command=canvas.yview)
        scroll_frame = ttk.Frame(canvas, style="Card.TFrame", padding=8)

        scroll_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        canvas.create_window((0, 0), window=scroll_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        selected_vars = []
        for idx, p in enumerate(pending_list):
            var = tk.BooleanVar(value=True)
            selected_vars.append((var, p))

            row_card = ttk.Frame(scroll_frame, style="Inner.TFrame", padding=8)
            row_card.pack(fill=tk.X, pady=(0, 6))

            miss_eps = p["missing_episodes"]
            if len(miss_eps) <= 12:
                eps_str = ", ".join(str(e) for e in miss_eps)
            else:
                eps_str = ", ".join(str(e) for e in miss_eps[:12]) + f"... (+{len(miss_eps) - 12} más)"

            chk_text = (
                f"[{p['genre']}] {p['franchise']} — {p['subfolder']}  "
                f"(Tienes {p['downloaded_count']} de {p['total_count']} caps)"
            )
            ttk.Checkbutton(row_card, text=chk_text, variable=var).pack(anchor="w")
            ttk.Label(
                row_card,
                text=f"   ⚠ Faltan {len(miss_eps)} capítulo(s): [ Cap {eps_str} ]",
                style="InnerSub.TLabel", foreground=self.warning_color, wraplength=600
            ).pack(anchor="w", pady=(2, 0))

        # Botones inferiores de la ventana de revisión
        btn_row = ttk.Frame(container)
        btn_row.pack(fill=tk.X)

        def _confirm_download():
            chosen = [item for v, item in selected_vars if v.get()]
            dlg.destroy()
            if chosen:
                self.start_pending_downloads(custom_pending_list=chosen)

        ttk.Button(
            btn_row,
            text=f"🚀 Descargar Capítulos Faltantes con Agente IA ({total_missing} caps)",
            style="Action.TButton",
            command=_confirm_download
        ).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8))

        ttk.Button(
            btn_row, text="Cerrar", width=10,
            style="Secondary.TButton", command=dlg.destroy
        ).pack(side=tk.RIGHT)

    def start_pending_downloads(self, custom_pending_list=None):
        target_queue = custom_pending_list if custom_pending_list is not None else self.pending_episodes_queue
        if not target_queue:
            self.run_startup_inspection(prompt_user=True, show_if_complete=True)
            return

        if self.is_downloading:
            self.stop_download()

        self.download_session_id += 1
        current_session = self.download_session_id
        self.stop_requested = False
        self._set_downloading_ui_state(True)

        pending_copy = list(target_queue)

        threading.Thread(
            target=self._pending_worker,
            args=(pending_copy, current_session),
            daemon=True
        ).start()

    def _pending_worker(self, pending_items, session_id):
        def is_cancelled():
            return self.stop_requested or self.download_session_id != session_id

        total_groups = len(pending_items)
        self.log("=" * 48)
        self.log(f"📥 [Agente IA] DESCARGANDO CAPÍTULOS FALTANTES ({total_groups} temporada(s) con failover multi-servidor)")
        self.log("=" * 48)

        still_missing_after_pass1 = []

        for idx, p_item in enumerate(pending_items, 1):
            if is_cancelled():
                break

            fran = p_item["franchise"]
            sub = p_item["subfolder"]
            genre = p_item["genre"]
            target_folder = p_item["target_folder"]
            anime_item = p_item["anime_item"]
            missing_eps = p_item["missing_episodes"]

            os.makedirs(target_folder, exist_ok=True)
            self._set_overall_status(
                f"Completando [{idx}/{total_groups}]: {fran} ({sub}) — {len(missing_eps)} cap(s) faltantes",
                session_id=session_id
            )
            self.log(f"📂 [{idx}/{total_groups}] Completando '{fran}' ({sub}): faltan caps {missing_eps}")

            self._download_episode_list(
                anime_item, missing_eps, target_folder, fran, sub,
                genre_name=genre, session_id=session_id
            )

            # Verificar en disco si algún capítulo sigue faltando para lanzar rescate profundo
            if not is_cancelled():
                remaining = [
                    ep for ep in missing_eps
                    if not self.agent.find_existing_episode_file(target_folder, ep)
                ]
                if remaining:
                    p_retry = dict(p_item)
                    p_retry["missing_episodes"] = remaining
                    still_missing_after_pass1.append(p_retry)

        # Segundo Pase de Rescate Automático del Agente IA si algún capítulo falló en el primer intento
        if still_missing_after_pass1 and not is_cancelled():
            self.log("🔄 [Agente IA] Iniciando Segundo Pase de Rescate en proveedores alternativos para capítulos pendientes...")
            for p_retry in still_missing_after_pass1:
                if is_cancelled():
                    break
                self._download_episode_list(
                    p_retry["anime_item"], p_retry["missing_episodes"], p_retry["target_folder"],
                    p_retry["franchise"], p_retry["subfolder"],
                    genre_name=p_retry["genre"], session_id=session_id
                )

        if is_cancelled():
            self._finish_download("Descarga de pendientes cancelada.", cancelled=True, session_id=session_id)
        else:
            self.pending_episodes_queue = []
            self._finish_download("¡Verificación y descarga de capítulos faltantes completada!", cancelled=False, session_id=session_id)
            self.root.after(400, lambda: self.run_startup_inspection(prompt_user=False))

    # =========================================================================
    # MÉTODOS DEL AGENTE ORGANIZADOR Y RECOMENDADOR
    # =========================================================================
    def _refresh_agent_stats_ui(self, inventory=None):
        dest = self.folder_var.get().strip() or self.destination_dir
        inv = inventory or self.agent.get_library_inventory(dest, include_linked=True)
        stats = self.agent.memory.get("stats", {})
        dups_prev = stats.get("duplicates_prevented", 0) + stats.get("duplicates_removed", 0)
        organized = stats.get("files_organized", 0)
        linked_cnt = len(self.agent.get_linked_storage_dirs())
        disc_badge = f" • 💾 {linked_cnt + 1}" if linked_cnt > 0 else ""

        self.lbl_folder_count_badge.config(
            text=f"📚 {inv['total_animes']} Series • {inv['total_episodes']} Caps{disc_badge}"
        )
        self.lbl_agent_stats.config(
            text=(
                f"📚 En carpeta: {inv['total_animes']} Anime(s) ({inv['total_episodes']} caps)  •  "
                f"🛡 Duplicados evitados: {dups_prev}  •  "
                f"📂 Acomodados: {organized}"
            )
        )

    def _run_quick_agent_prompt(self, text):
        self.entry_agent_ask.delete(0, tk.END)
        self.entry_agent_ask.insert(0, text)
        self.ask_agent()

    def ask_agent(self):
        q = self.entry_agent_ask.get().strip()
        dest = self.folder_var.get().strip() or self.destination_dir
        self.agent_reply_text.delete("1.0", tk.END)
        self.agent_reply_text.insert("1.0", f"🤖 Consultando al Agente para: '{q}'...")

        def worker():
            reply = self.agent.answer_user_query(q, dest, service=self.service)
            self.root.after(0, lambda: self._on_agent_task_done(reply))
            self.log(reply)

        threading.Thread(target=worker, daemon=True).start()

    def run_agent_recommendations(self):
        dest = self.folder_var.get().strip() or self.destination_dir
        self.agent_reply_text.delete("1.0", tk.END)
        self.agent_reply_text.insert("1.0", "🤖 Analizando tus géneros favoritos y buscando recomendaciones nuevas...")

        def worker():
            rec_txt, _ = self.agent.get_recommendations(dest, self.service, limit=5)
            self.root.after(0, lambda: self._on_agent_task_done(rec_txt))
            self.log(rec_txt)

        threading.Thread(target=worker, daemon=True).start()

    def run_agent_organize(self):
        dest = self.folder_var.get().strip() or self.destination_dir
        sep_genre = self.var_separate_by_genre.get()

        def worker():
            rep = self.agent.scan_and_organize_directory(
                dest, dry_run=False, separate_by_genre=sep_genre, log_callback=self.log
            )
            mb = rep["bytes_saved"] / (1024 * 1024)
            summary = (
                f"🤖 Organización y verificación MP4 completada:\n"
                f"• Archivos acomodados por género/temporada: {rep['files_moved']}\n"
                f"• Archivos repetidos o corruptos eliminados: {rep['duplicates_removed']} ({mb:.1f} MB liberados)\n"
                f"• Total en tu carpeta: {rep['total_franchises']} anime(s), {rep['total_episodes']} capítulo(s)."
            )
            self.root.after(0, lambda: self._on_agent_task_done(summary))

        threading.Thread(target=worker, daemon=True).start()

    def _on_agent_task_done(self, summary):
        self._refresh_agent_stats_ui()
        self.refresh_library_tab()
        self.agent_reply_text.delete("1.0", tk.END)
        self.agent_reply_text.insert("1.0", summary)

    # =========================================================================
    # UTILIDADES DE INTERFAZ Y CANCELACIÓN INSTANTÁNEA
    # =========================================================================
    def _set_spin_count(self, val):
        self.spin_count.delete(0, tk.END)
        self.spin_count.insert(0, str(val))

    def _set_ep_choice(self, val):
        self.entry_ep_choice.delete(0, tk.END)
        self.entry_ep_choice.insert(0, val)

    def clear_logs(self):
        self.log_history.clear()
        self.log_text.delete("1.0", tk.END)
        self.show_toast("🗑 Registro limpiado.", level="info")

    def copy_logs(self):
        content = self.log_text.get("1.0", tk.END).strip()
        if not content:
            self.show_toast("💡 No hay texto en el registro para copiar.", level="warn")
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(content)
        self.show_toast("📋 Registro copiado al portapapeles.", level="success")

    def set_log_filter(self, filter_mode):
        self.active_log_filter = filter_mode
        self.log_text.delete("1.0", tk.END)
        for ts, msg, tag in self.log_history:
            if self._log_matches_filter(tag, filter_mode):
                self.log_text.insert(tk.END, f"[{ts}] ", "muted")
                if tag:
                    self.log_text.insert(tk.END, msg + "\n", tag)
                else:
                    self.log_text.insert(tk.END, msg + "\n")
        self.log_text.see(tk.END)
        labels = {"all": "Todos", "success": "Solo Éxitos", "alerts": "Alertas y Seguridad"}
        self.show_toast(f"🔎 Filtro de registro: {labels.get(filter_mode, filter_mode)}", level="info")

    @staticmethod
    def _log_matches_filter(tag, filter_mode):
        if filter_mode == "all":
            return True
        if filter_mode == "success":
            return tag == "success"
        if filter_mode == "alerts":
            return tag in ("warn", "error")
        return True

    def choose_folder(self):
        selected = filedialog.askdirectory(
            initialdir=self.folder_var.get(),
            title="Selecciona la carpeta donde guardar los animes"
        )
        if selected:
            try:
                safe_dir = validate_safe_directory(selected)
            except SecurityError as exc:
                messagebox.showerror("🛡️ Carpeta no permitida", str(exc))
                self.log(f"🛡️ [Seguridad] {exc}")
                return
            self.destination_dir = safe_dir
            self.folder_var.set(self.destination_dir)
            self._save_current_settings()
            self.log(f"📁 Carpeta de destino actualizada y guardada: {self.destination_dir}")
            self.run_startup_inspection(prompt_user=True)

    def open_destination_folder(self):
        folder = self.folder_var.get().strip() or os.path.abspath("descargas")
        os.makedirs(folder, exist_ok=True)
        if sys.platform == "win32":
            os.startfile(folder)
        else:
            subprocess.run(["xdg-open", folder])

    def log(self, message):
        timestamp = time.strftime("%H:%M:%S")
        tag = None
        if any(k in message for k in ["✔", "🎉", "✨"]):
            tag = "success"
        elif any(k in message for k in ["✗", "Error", "🛡️"]):
            tag = "error"
        elif any(k in message for k in ["⚠️", "⏹", "Omitiendo", "💡", "🗑"]):
            tag = "warn"
        elif any(k in message for k in ["🚀", "🎌", "📂", "📁", "🤖", "📊", "📥", "▶", "==="]):
            tag = "accent"

        def _append():
            self.log_history.append((timestamp, message, tag))
            if len(self.log_history) > 500:
                self.log_history.pop(0)
            if not self._log_matches_filter(tag, self.active_log_filter):
                return
            self.log_text.insert(tk.END, f"[{timestamp}] ", "muted")
            if tag:
                self.log_text.insert(tk.END, message + "\n", tag)
            else:
                self.log_text.insert(tk.END, message + "\n")
            self.log_text.see(tk.END)

        self.root.after(0, _append)

    def stop_download(self):
        """
        Cancela la descarga en curso DE INMEDIATO, cierra las conexiones activas,
        limpia las barras individuales y desbloquea los botones al instante.
        """
        self.stop_requested = True
        self.download_session_id += 1
        self.service.abort_active_requests()
        self._set_downloading_ui_state(False)
        self._clear_all_task_bars()
        self.status_overall.config(text="Estado: Descarga cancelada. Listo para una nueva descarga.")
        self.log("⏹ Descarga cancelada inmediatamente. Controles listos para iniciar una nueva descarga.")

    # =========================================================================
    # GESTIÓN DE BARRAS DE PROGRESO INDIVIDUALES POR DESCARGA
    # =========================================================================
    def _clear_all_task_bars(self):
        for tkey, tdata in list(self.task_bars.items()):
            try:
                tdata["frame"].destroy()
            except Exception:
                pass
        self.task_bars.clear()
        self.lbl_pct_badge.config(text="0 activas")
        if not self.lbl_no_active_downloads.winfo_ismapped():
            self.lbl_no_active_downloads.pack(anchor="w", pady=4)

    def _init_task_bar(self, task_key, display_title, initial_status="Buscando servidor...", session_id=None):
        def _create():
            if session_id is not None and self.download_session_id != session_id:
                return
            if self.lbl_no_active_downloads.winfo_ismapped():
                self.lbl_no_active_downloads.pack_forget()

            # Si ya existen barras de capítulos completados al 100%, limpiar las terminadas para dar espacio
            if len(self.task_bars) >= 4:
                for old_k, old_d in list(self.task_bars.items()):
                    if old_d.get("done"):
                        try:
                            old_d["frame"].destroy()
                        except Exception:
                            pass
                        self.task_bars.pop(old_k, None)

            if task_key in self.task_bars:
                self.task_bars[task_key]["lbl_title"].config(text=f"⬇ {display_title}")
                self.task_bars[task_key]["lbl_stats"].config(text=initial_status)
                return

            row_frame = ttk.Frame(self.slots_container, style="Inner.TFrame", padding=(8, 5))
            row_frame.pack(fill=tk.X, pady=(0, 4))

            top_line = ttk.Frame(row_frame, style="Inner.TFrame")
            top_line.pack(fill=tk.X, pady=(0, 3))

            lbl_t = ttk.Label(
                top_line, text=f"⬇ {display_title}",
                style="Inner.TLabel", font=("Segoe UI", 8, "bold")
            )
            lbl_t.pack(side=tk.LEFT)

            lbl_s = ttk.Label(
                top_line, text=initial_status,
                style="InnerSub.TLabel", font=("Consolas", 8)
            )
            lbl_s.pack(side=tk.RIGHT)

            pbar = ttk.Progressbar(row_frame, style="TProgressbar", mode="determinate", maximum=100)
            pbar.pack(fill=tk.X)

            self.task_bars[task_key] = {
                "frame": row_frame,
                "lbl_title": lbl_t,
                "lbl_stats": lbl_s,
                "bar": pbar,
                "done": False,
            }
            active_cnt = sum(1 for d in self.task_bars.values() if not d.get("done"))
            self.lbl_pct_badge.config(text=f"{active_cnt} activa(s)")

        self.root.after(0, _create)

    def _update_task_bar(
        self, task_key, percentage, mb_down, mb_total,
        speed_mbps=0.0, eta_str="--:--", server_name="", session_id=None
    ):
        def _upd():
            if session_id is not None and self.download_session_id != session_id:
                return
            tdata = self.task_bars.get(task_key)
            if not tdata:
                return
            tdata["bar"]["value"] = percentage
            if server_name and "[" not in tdata["lbl_title"].cget("text"):
                cur_t = tdata["lbl_title"].cget("text")
                tdata["lbl_title"].config(text=f"{cur_t} [{server_name}]")
            tdata["lbl_stats"].config(
                text=f"{percentage:.1f}% • {mb_down:.1f}/{mb_total:.1f} MB • ⚡ {speed_mbps:.2f} MB/s • ⏱ {eta_str}"
            )
        self.root.after(0, _upd)

    def _complete_task_bar(self, task_key, success=True, session_id=None):
        def _done():
            if session_id is not None and self.download_session_id != session_id:
                return
            tdata = self.task_bars.get(task_key)
            if not tdata:
                return
            tdata["done"] = True
            if success:
                tdata["bar"].configure(style="Done.Horizontal.TProgressbar")
                tdata["bar"]["value"] = 100
                cur_t = tdata["lbl_title"].cget("text").replace("⬇ ", "✔ ")
                tdata["lbl_title"].config(text=cur_t, foreground=self.success_color)
                tdata["lbl_stats"].config(text="100% • Completado", foreground=self.success_color)
            else:
                tdata["lbl_stats"].config(text="✗ Error", foreground=self.danger_color)

            active_cnt = sum(1 for d in self.task_bars.values() if not d.get("done"))
            self.lbl_pct_badge.config(text=f"{active_cnt} activa(s)")

            # Retirar la barra completada tras 1.2s si aún hay más descargas en cola
            def _AutoRemove():
                if task_key in self.task_bars and len(self.task_bars) > 1:
                    try:
                        self.task_bars[task_key]["frame"].destroy()
                    except Exception:
                        pass
                    self.task_bars.pop(task_key, None)

            self.root.after(1200, _AutoRemove)

        self.root.after(0, _done)

    def _set_downloading_ui_state(self, active):
        self.is_downloading = active
        if active:
            self._clear_all_task_bars()
            self.btn_start_genre.config(state="disabled")
            self.btn_download_single.config(state="disabled")
            self.btn_agent_pending.config(state="disabled")
            self.btn_quick_pending.config(state="disabled")
            self.btn_stop_global.config(state="normal")
        else:
            self.btn_start_genre.config(state="normal")
            if self.individual_selected:
                self.btn_download_single.config(state="normal")
            if self.pending_episodes_queue:
                self.btn_agent_pending.config(state="normal")
                self.btn_quick_pending.config(state="normal")
            self.btn_stop_global.config(state="disabled")

    # =========================================================================
    # LÓGICA DE DESCARGA POR GÉNERO (MULTI-HILO + CANCELACIÓN INSTANTÁNEA)
    # =========================================================================
    def start_genre_download(self):
        if self.is_downloading:
            self.stop_download()

        self._save_current_settings()
        category_name = self.combo_category.get() if hasattr(self, "combo_category") else DEFAULT_CATEGORY_NAME
        genre_name = self.combo_genre.get()
        try:
            count = int(self.spin_count.get())
            if count <= 0:
                count = 3
        except ValueError:
            count = 3

        dest_dir = self.folder_var.get().strip() or str(DEFAULT_DOWNLOADS_DIR)
        try:
            dest_dir = validate_safe_directory(dest_dir)
            self.folder_var.set(dest_dir)
        except SecurityError as exc:
            messagebox.showerror("🛡️ Carpeta no permitida", str(exc))
            self.log(f"🛡️ [Seguridad] {exc}")
            return

        os.makedirs(dest_dir, exist_ok=True)

        include_seasons = self.var_all_seasons.get()
        include_movies = self.var_include_movies.get()
        skip_existing = self.var_agent_skip_existing.get()

        self.download_session_id += 1
        current_session = self.download_session_id
        self.stop_requested = False
        self._set_downloading_ui_state(True)

        threading.Thread(
            target=self._genre_worker,
            args=(category_name, genre_name, count, dest_dir, include_seasons, include_movies, skip_existing, current_session),
            daemon=True
        ).start()

    def _genre_worker(self, category_name, genre_name, count, dest_dir, include_seasons, include_movies, skip_existing, session_id):
        def is_cancelled():
            return self.stop_requested or self.download_session_id != session_id

        workers = self._get_parallel_workers()
        cat_cfg = MEDIA_CATEGORIES.get(category_name, {})
        is_archive_cat = (cat_cfg.get("provider") == "archive")
        folder_category = cat_cfg.get("folder_name") or genre_name

        self.log("=" * 48)
        self.log(f"🚀 DESCARGA [{category_name}] — {genre_name.upper()} ({count} título(s) | ⚡ {workers}x paralelo)")
        self.log("=" * 48)

        self._set_overall_status(f"Buscando {count} título(s) en '{category_name} / {genre_name}'...", session_id=session_id)

        def on_agent_skip(title, existing_folder, ep_cnt):
            if not is_cancelled():
                self.log(f"🤖 [Agente] Omitiendo '{title}' (ya existe en '{existing_folder}' con {ep_cnt} caps). Buscando otro...")

        animes = self.service.get_by_genre(
            genre_name, limit=count, agent=self.agent,
            dest_dir=dest_dir, skip_existing=skip_existing,
            on_skip=on_agent_skip, should_stop=is_cancelled,
            category=category_name
        )

        if is_cancelled():
            return

        if not animes:
            self.log(f"✗ No se encontraron títulos nuevos para '{category_name} / {genre_name}'.")
            self._finish_download("No se encontraron títulos nuevos.", cancelled=True, session_id=session_id)
            return

        self.log(f"✔ {len(animes)} título(s) seleccionados por el Agente:")
        for idx, a in enumerate(animes, 1):
            self.log(f"   [{idx}] [{a.get('source', 'Web')}] {a['title']}")

        total_animes = len(animes)

        for anime_idx, base_anime in enumerate(animes, start=1):
            if is_cancelled():
                break

            raw_franchise_name = base_anime['title']
            effective_genre_hint = folder_category if is_archive_cat else genre_name
            sep_genre = self.var_separate_by_genre.get()

            # Auto-cambiar a otro disco/memoria vinculado si el actual se llenó o desconectó
            active_dest, switched = self.agent.resolve_best_destination_dir(dest_dir)
            if switched:
                dest_dir = active_dest
                os.makedirs(dest_dir, exist_ok=True)
                self.destination_dir = dest_dir
                self.root.after(0, lambda d=dest_dir: self.folder_var.set(d))
                self.log(f"💾 [Multi-Disco] Espacio bajo en disco anterior; cambiando automáticamente a: {dest_dir}")

            franchise_dir, canonical_franchise, assigned_genre = self.agent.resolve_franchise_directory(
                raw_franchise_name, dest_dir, genre_hint=effective_genre_hint, separate_by_genre=sep_genre
            )
            safe_franchise = sanitize_filename(canonical_franchise)

            # Descargar portada cover.jpg si está activada en Ajustes y disponible
            if self.var_download_covers.get() and base_anime.get("image"):
                download_cover_image(base_anime["image"], franchise_dir, session=self.service.session, base_dir=dest_dir)

            self.log(f"[{anime_idx}/{total_animes}] 🎬 [{assigned_genre}] {canonical_franchise}")
            self._set_overall_status(
                f"Título {anime_idx}/{total_animes}: [{assigned_genre}] {canonical_franchise}",
                session_id=session_id
            )

            if is_archive_cat or self.service._is_archive_item(base_anime):
                franchise_items = [base_anime]
            elif include_seasons or include_movies:
                franchise_items = self.service.get_franchise(base_anime['slug'], raw_franchise_name)
            else:
                franchise_items = [base_anime]

            seen_item_slugs = set()
            for f_item in franchise_items:
                if is_cancelled():
                    break

                f_slug = f_item.get('slug', '')
                if f_slug in seen_item_slugs:
                    continue
                seen_item_slugs.add(f_slug)

                title = f_item['title']
                item_type = f_item.get('type', 'TV')
                if self.service._is_archive_item(f_item):
                    subfolder_name = "Películas" if item_type == "Película" else "Episodios"
                else:
                    subfolder_name = f_item.get('subfolder') or self.agent.classify_subfolder(title, item_type)

                is_movie_or_ova = subfolder_name in ("Películas", "OVAs", "Especiales") or any(
                    k in item_type.lower() for k in ['película', 'pelicula', 'ova', 'especial']
                )
                if not is_archive_cat and is_movie_or_ova and not include_movies:
                    self.log(f"   ⚠️ Omitiendo {title} (Películas/OVAs desactivadas)")
                    continue

                if not is_archive_cat and not is_movie_or_ova and not f_item.get('is_main', False) and not include_seasons:
                    self.log(f"   ⚠️ Omitiendo temporada extra: {title}")
                    continue

                target_folder = os.path.join(franchise_dir, subfolder_name)
                os.makedirs(target_folder, exist_ok=True)

                episodes = self.service.get_episodes(f_item)
                if is_cancelled():
                    break

                src_label = f_item.get('source', 'JKAnime + TioAnime')
                self.log(f"   📂 {assigned_genre}/{safe_franchise}/{subfolder_name}/ — {title} ({len(episodes)} video(s) en {src_label})")

                self._download_episode_list(
                    f_item, episodes, target_folder, canonical_franchise,
                    subfolder_name, genre_name=assigned_genre, session_id=session_id,
                    storage_root=dest_dir
                )

        if not is_cancelled() and skip_existing and not is_archive_cat:
            self.agent.scan_and_organize_directory(
                dest_dir, dry_run=False, separate_by_genre=self.var_separate_by_genre.get(), log_callback=self.log
            )

        if not is_cancelled():
            self._finish_download("Descargas completadas y organizadas.", cancelled=False, session_id=session_id)

    # =========================================================================
    # LÓGICA DE BÚSQUEDA INDIVIDUAL MULTI-CATEGORÍA
    # =========================================================================
    def search_individual(self):
        query = self.entry_search.get().strip()
        if not query:
            return

        chosen_cat = self.combo_search_cat.get() if hasattr(self, "combo_search_cat") else "🌐 Todas las Categorías"
        self.lbl_selected_title.config(text=f"🔎 Buscando '{query}' en {chosen_cat}...")
        self.listbox_search.delete(0, tk.END)
        self.btn_download_single.config(state="disabled")

        def worker():
            results = self.service.search(query, category=chosen_cat)
            self.root.after(0, lambda: self._on_individual_search_done(results))

        threading.Thread(target=worker, daemon=True).start()

    def _on_individual_search_done(self, results):
        self.individual_results = results
        if not results:
            self.lbl_selected_title.config(text="✗ No se encontraron animes con ese nombre.")
            return

        dest_dir = self.folder_var.get().strip() or self.destination_dir
        for item in results:
            exists, _, _, ep_cnt, s_root, is_on = self.agent.find_existing_franchise_anywhere(item['title'], dest_dir)
            if exists:
                drv_tag = os.path.splitdrive(s_root)[0] if s_root else ""
                loc_tag = f" ({drv_tag}{'' if is_on else ' Offline'})" if drv_tag and len(self.agent.get_linked_storage_dirs()) > 0 else ""
                tag_exists = f" [✓ Ya descargada{loc_tag}: {ep_cnt} caps]"
            else:
                tag_exists = ""
            self.listbox_search.insert(tk.END, f" [{item.get('source', 'Web')}]  {item['title']}{tag_exists}")

        self.lbl_selected_title.config(text=f"✔ {len(results)} resultado(s). Haz clic en uno de la lista.")

    def on_select_search_item(self, event):
        sel = self.listbox_search.curselection()
        if not sel:
            return

        idx = sel[0]
        if idx >= len(self.individual_results):
            return

        self.individual_selected = self.individual_results[idx]
        self.lbl_selected_title.config(text=f"⏳ Consultando episodios de {self.individual_selected['title']}...")
        self.btn_download_single.config(state="disabled")

        def worker():
            episodes = self.service.get_episodes(self.individual_selected)
            self.root.after(0, lambda: self._on_individual_episodes_loaded(episodes))

        threading.Thread(target=worker, daemon=True).start()

    def _on_individual_episodes_loaded(self, episodes):
        self.individual_episodes = episodes
        total = len(episodes)

        dest_dir = self.folder_var.get().strip() or self.destination_dir
        canon = self.agent.extract_canonical_franchise(self.individual_selected['title'], dest_dir)
        if self.service._is_archive_item(self.individual_selected):
            genre_f = self.individual_selected.get('category_folder') or 'Series de TV'
            sub = 'Películas' if self.individual_selected.get('type') == 'Película' else 'Episodios'
        else:
            genre_f = self.agent.detect_franchise_genre(canon)
            sub = self.agent.classify_subfolder(self.individual_selected['title'])

        self.lbl_selected_title.config(
            text=f"✔ {self.individual_selected['title']} ({total} video(s)) ➔ {genre_f}/{canon}/{sub}"
        )
        self.btn_download_single.config(state="normal")

    def start_single_download(self):
        if not self.individual_selected or not self.individual_episodes:
            return

        if self.is_downloading:
            self.stop_download()

        self._save_current_settings()
        include_franchise = self.var_search_franchise.get()
        ep_input = self.entry_ep_choice.get().strip().lower()
        to_download = []

        if not include_franchise:
            if ep_input in ["todos", "all", "a", ""]:
                to_download = self.individual_episodes
            elif ep_input in ["ultimo", "último", "u"]:
                to_download = [self.individual_episodes[-1]]
            elif "-" in ep_input:
                try:
                    start, end = map(int, ep_input.split("-"))
                    to_download = [ep for ep in self.individual_episodes if start <= ep <= end]
                except ValueError:
                    messagebox.showerror("Error", "Rango no válido. Ejemplo correcto: 1-12")
                    return
            else:
                try:
                    single_ep = int(ep_input)
                    if single_ep in self.individual_episodes:
                        to_download = [single_ep]
                    else:
                        messagebox.showerror("Error", f"El capítulo {single_ep} no está disponible.")
                        return
                except ValueError:
                    messagebox.showerror("Error", "Opción no reconocida. Usa 'Todos', 'Ultimo', '1' o '1-12'.")
                    return

        dest_dir = self.folder_var.get().strip() or str(DEFAULT_DOWNLOADS_DIR)
        try:
            dest_dir = validate_safe_directory(dest_dir)
            self.folder_var.set(dest_dir)
        except SecurityError as exc:
            messagebox.showerror("🛡️ Carpeta no permitida", str(exc))
            self.log(f"🛡️ [Seguridad] {exc}")
            return
        os.makedirs(dest_dir, exist_ok=True)

        self.download_session_id += 1
        current_session = self.download_session_id
        self.stop_requested = False
        self._set_downloading_ui_state(True)

        threading.Thread(
            target=self._single_worker,
            args=(self.individual_selected, to_download, dest_dir, include_franchise, current_session),
            daemon=True
        ).start()

    def _single_worker(self, anime_item, episodes_to_download, dest_dir, include_franchise, session_id):
        def is_cancelled():
            return self.stop_requested or self.download_session_id != session_id

        anime_title = anime_item['title']
        is_archive = self.service._is_archive_item(anime_item)
        franchise_items = (
            [anime_item]
            if is_archive or not include_franchise
            else self.service.get_franchise(anime_item['slug'], anime_title)
        )
        if is_cancelled():
            return

        web_genre_hint = (
            anime_item.get('category_folder')
            if is_archive
            else (anime_item.get('genre') or next((x.get('genre') for x in franchise_items if x.get('genre')), None))
        )

        # Auto-cambiar a otro disco/memoria vinculado si el actual se llenó o desconectó
        active_dest, switched = self.agent.resolve_best_destination_dir(dest_dir)
        if switched:
            dest_dir = active_dest
            os.makedirs(dest_dir, exist_ok=True)
            self.destination_dir = dest_dir
            self.root.after(0, lambda d=dest_dir: self.folder_var.set(d))
            self.log(f"💾 [Multi-Disco] Espacio bajo en disco anterior; cambiando automáticamente a: {dest_dir}")

        franchise_dir, canonical_franchise, assigned_genre = self.agent.resolve_franchise_directory(
            anime_title, dest_dir, genre_hint=web_genre_hint, separate_by_genre=self.var_separate_by_genre.get()
        )
        safe_franchise = sanitize_filename(canonical_franchise)

        if self.var_download_covers.get() and anime_item.get("image"):
            download_cover_image(anime_item["image"], franchise_dir, session=self.service.session, base_dir=dest_dir)

        workers = self._get_parallel_workers()
        self.log("=" * 48)
        self.log(f"⬇ DESCARGANDO: {anime_title} (⚡ {workers}x paralelo)")
        self.log(f"🤖 Agente asignó carpeta: {assigned_genre} / {safe_franchise}")
        self.log("=" * 48)
        self._set_overall_status(f"Descargando: [{assigned_genre}] {canonical_franchise}", session_id=session_id)

        if include_franchise and not is_archive:
            self.log(f"🎬 Franquicia completa: {len(franchise_items)} elemento(s)")
            for f_item in franchise_items:
                if is_cancelled():
                    break
                t = f_item['title']
                i_type = f_item.get('type', 'TV')
                subfolder = f_item.get('subfolder') or self.agent.classify_subfolder(t, i_type)
                save_folder = os.path.join(franchise_dir, subfolder)
                os.makedirs(save_folder, exist_ok=True)

                eps = self.service.get_episodes(f_item)
                if is_cancelled():
                    break
                self.log(f"📂 {t} ➔ {assigned_genre}/{safe_franchise}/{subfolder}/ ({len(eps)} caps)")
                self._download_episode_list(
                    f_item, eps, save_folder, canonical_franchise, subfolder,
                    genre_name=assigned_genre, session_id=session_id, storage_root=dest_dir
                )
        else:
            subfolder = (
                ("Películas" if anime_item.get("type") == "Película" else "Episodios")
                if is_archive
                else self.agent.classify_subfolder(anime_title)
            )
            save_folder = os.path.join(franchise_dir, subfolder)
            os.makedirs(save_folder, exist_ok=True)
            self.log(f"📂 Guardando en: {assigned_genre}/{safe_franchise}/{subfolder}/")
            self._download_episode_list(
                anime_item, episodes_to_download, save_folder, canonical_franchise,
                subfolder, genre_name=assigned_genre, session_id=session_id, storage_root=dest_dir
            )

        if not is_cancelled():
            self._finish_download("Descarga individual finalizada y organizada.", cancelled=False, session_id=session_id)

    def _download_episode_list(
        self, anime_item, episodes, save_folder, canonical_franchise,
        subfolder, genre_name="", session_id=None, storage_root=None
    ):
        """
        Descarga una lista de episodios soportando ejecución paralela multi-hilo
        (1 a 4 capítulos simultáneos), anti-duplicados multi-dispositivo (online y offline),
        velocímetro en vivo, ETA y respaldo yt-dlp.
        """
        def is_cancelled():
            return self.stop_requested or (session_id is not None and self.download_session_id != session_id)

        title = anime_item['title']
        safe_title = sanitize_filename(title)
        parallel_workers = self._get_parallel_workers()
        active_root = storage_root or self.folder_var.get().strip() or self.destination_dir

        # Filtrar primero capítulos ya existentes en el disco activo o en cualquier memoria/disco vinculado
        to_process = []
        for ep_num in episodes:
            if is_cancelled():
                return
            exists_any, detail_lbl, found_root, is_on = self.agent.find_existing_episode_anywhere(
                canonical_franchise, subfolder, ep_num, save_folder, primary_dir=active_root
            )
            if exists_any:
                self.agent.record_duplicate_prevented()
                if found_root and os.path.normcase(os.path.abspath(found_root)) != os.path.normcase(os.path.abspath(active_root)):
                    status_tag = "conectado" if is_on else "desconectado/indexado"
                    self.log(
                        f"   🤖 [Agente Multi-Disco] Cap {ep_num:02d} ya existe en '{found_root}' ({status_tag}). Omitido sin repetir."
                    )
                else:
                    self.log(f"   🤖 [Agente] Cap {ep_num:02d} ya existe ({detail_lbl}). Omitido.")
            else:
                to_process.append(ep_num)

        if not to_process or is_cancelled():
            return

        def _download_single_ep(ep_num):
            if is_cancelled():
                return False

            short_t = title if len(title) <= 26 else title[:24] + "…"
            display_title = f"{short_t} — Cap {ep_num:02d}"
            task_key = f"{session_id}_{safe_title}_{ep_num}"

            self._init_task_bar(
                task_key, display_title,
                initial_status="🤖 Buscando proveedores y servidores...",
                session_id=session_id
            )

            if self.service._is_archive_item(anime_item):
                filename = f"{safe_title} - Cap {ep_num:02d}.mp4"
            else:
                filename = f"{safe_title} - Cap {ep_num:02d} [Sub Español].mp4"
            dest_file = os.path.join(save_folder, filename)

            # El Agente IA recorre bajo demanda TODOS los proveedores (JKAnime, TioAnime, AnimeFLV)
            # y todos los servidores (Mediafire, YourUpload, Mp4upload, Streamtape, Directo, Okru, VOE, Streamwish...)
            attempt_idx = 0
            for direct_url, server_name, req_headers in self.service.iter_download_candidates(anime_item, ep_num):
                if is_cancelled():
                    return False

                attempt_idx += 1
                if attempt_idx == 1:
                    self.log(f"   ⬇ Cap {ep_num:02d} desde {server_name}...")
                else:
                    self.log(f"   🔄 [Agente IA] Probando servidor alternativo #{attempt_idx}: {server_name} para Cap {ep_num:02d}...")

                self._init_task_bar(
                    task_key, f"{display_title} [{server_name}]",
                    initial_status=f"Conectando (Opción #{attempt_idx})...",
                    session_id=session_id
                )

                class ProgressHandler:
                    def __init__(self, gui, tkey, srv, sid):
                        self.gui = gui
                        self.tkey = tkey
                        self.srv = srv
                        self.sid = sid

                    def update(self, task_id=None, total=None, completed=0, speed_mbps=0.0, eta_str="--:--"):
                        if self.sid is not None and self.gui.download_session_id != self.sid:
                            return
                        if total and total > 0:
                            pct = (completed / total) * 100
                            mb_down = completed / (1024 * 1024)
                            mb_tot = total / (1024 * 1024)
                            self.gui._update_task_bar(
                                self.tkey, pct, mb_down, mb_tot,
                                speed_mbps=speed_mbps, eta_str=eta_str,
                                server_name=self.srv, session_id=self.sid
                            )

                handler = ProgressHandler(self, task_key, server_name, session_id)
                base_root = active_root
                ok = download_file(
                    direct_url, dest_file, custom_headers=req_headers,
                    progress=handler, task_id=1, should_stop=is_cancelled,
                    base_dir=base_root, security_callback=self.log
                )

                if is_cancelled():
                    return False

                # El Agente IA verifica que el archivo descargado exista y sea un video íntegro en disco
                integrity_ok = (
                    verify_mp4_integrity(dest_file)
                    if self.var_strict_mp4_security.get()
                    else (os.path.exists(dest_file) and os.path.getsize(dest_file) > 100 * 1024)
                )
                if ok and integrity_ok:
                    self._complete_task_bar(task_key, success=True, session_id=session_id)
                    self.agent.register_downloaded_episode(
                        canonical_franchise, subfolder, ep_num, dest_file,
                        slug=anime_item.get("slug", ""), genre=genre_name,
                        storage_root=base_root
                    )
                    self.root.after(0, self._refresh_agent_stats_ui)
                    self.log(f"   ✔ [Verificado por Agente IA] Guardado desde {server_name}: {filename}")
                    return True

            if not is_cancelled():
                self._complete_task_bar(task_key, success=False, session_id=session_id)
                if attempt_idx == 0:
                    self.log(f"   ✗ Sin enlaces disponibles en ningún proveedor para Cap {ep_num:02d} ({title}).")
                else:
                    self.log(f"   ✗ Agotados los {attempt_idx} servidores probados para {filename}.")
            return False

        if parallel_workers <= 1 or len(to_process) == 1:
            for ep_num in to_process:
                if is_cancelled():
                    break
                _download_single_ep(ep_num)
        else:
            with ThreadPoolExecutor(max_workers=parallel_workers) as executor:
                futures = [executor.submit(_download_single_ep, ep_n) for ep_n in to_process]
                for fut in as_completed(futures):
                    if is_cancelled():
                        break
                    try:
                        fut.result()
                    except Exception:
                        pass

    # =========================================================================
    # ACTUALIZACIÓN THREAD-SAFE DE LA UI (PROTEGIDA POR SESSION_ID)
    # =========================================================================
    def _set_overall_status(self, text, session_id=None):
        def _upd():
            if session_id is not None and self.download_session_id != session_id:
                return
            self.status_overall.config(text=f"Estado: {text}")
        self.root.after(0, _upd)

    def _finish_download(self, message, cancelled=False, session_id=None):
        def _apply():
            if session_id is not None and self.download_session_id != session_id:
                return
            self._set_downloading_ui_state(False)
            self._refresh_agent_stats_ui()
            self.refresh_library_tab()
            self.status_overall.config(text=f"Estado: {message}")
            if not cancelled:
                self.lbl_pct_badge.config(text="✔ Completado")
                self.log(f"🎉 {message}")
                messagebox.showinfo(
                    "Proceso Completado",
                    f"{message}\n\nTus animes se encuentran organizados sin duplicados en:\n{self.folder_var.get()}"
                )
            else:
                self._clear_all_task_bars()

        self.root.after(0, _apply)


def main():
    root = tk.Tk()
    app = AnimeDownloaderApp(root)
    root.deiconify()
    root.lift()
    root.attributes("-topmost", True)
    root.after(600, lambda: root.attributes("-topmost", False))
    root.focus_force()
    root.mainloop()


if __name__ == "__main__":
    main()
