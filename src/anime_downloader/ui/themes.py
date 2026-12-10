"""
Sistema de Temas y Paletas de Color para Anime Downloader Pro.
Incluye 8 temas curados (oscuros, estilo anime/neón y claros) con soporte
para color de acento personalizado y cálculo automático de contraste.
"""

from copy import deepcopy

DEFAULT_THEME_NAME = "Catppuccin Mocha"

THEMES = {
    "Catppuccin Mocha": {
        "mode": "dark",
        "bg_base": "#11111b",
        "bg_color": "#181825",
        "card_color": "#1e1e2e",
        "card_alt": "#252538",
        "card_border": "#313244",
        "fg_color": "#cdd6f4",
        "fg_muted": "#a6adc8",
        "accent_color": "#89b4fa",
        "accent_hover": "#b4befe",
        "accent_fg": "#11111b",
        "success_color": "#a6e3a1",
        "success_hover": "#94e2d5",
        "danger_color": "#f38ba8",
        "danger_hover": "#eba0ac",
        "warning_color": "#f9e2af",
        "warning_hover": "#fae3b0",
    },
    "Cyberpunk Neón": {
        "mode": "dark",
        "bg_base": "#090a14",
        "bg_color": "#0f1021",
        "card_color": "#161830",
        "card_alt": "#1f2242",
        "card_border": "#383b6e",
        "fg_color": "#e8ecff",
        "fg_muted": "#9aa3d4",
        "accent_color": "#00f0ff",
        "accent_hover": "#7df9ff",
        "accent_fg": "#090a14",
        "success_color": "#39ff14",
        "success_hover": "#7dff63",
        "danger_color": "#ff2a85",
        "danger_hover": "#ff5ea3",
        "warning_color": "#ffd166",
        "warning_hover": "#ffe199",
    },
    "Tokyo Night": {
        "mode": "dark",
        "bg_base": "#16161e",
        "bg_color": "#1a1b26",
        "card_color": "#24283b",
        "card_alt": "#2c324b",
        "card_border": "#414868",
        "fg_color": "#c0caf5",
        "fg_muted": "#9aa5ce",
        "accent_color": "#7aa2f7",
        "accent_hover": "#9eceff",
        "accent_fg": "#16161e",
        "success_color": "#9ece6a",
        "success_hover": "#b9f27c",
        "danger_color": "#f7768e",
        "danger_hover": "#ff9ab0",
        "warning_color": "#e0af68",
        "warning_hover": "#f2c88b",
    },
    "Drácula Púrpura": {
        "mode": "dark",
        "bg_base": "#191a21",
        "bg_color": "#21222c",
        "card_color": "#282a36",
        "card_alt": "#343746",
        "card_border": "#44475a",
        "fg_color": "#f8f8f2",
        "fg_muted": "#bd93f9",
        "accent_color": "#bd93f9",
        "accent_hover": "#d6b8ff",
        "accent_fg": "#191a21",
        "success_color": "#50fa7b",
        "success_hover": "#80ff9e",
        "danger_color": "#ff5555",
        "danger_hover": "#ff7e7e",
        "warning_color": "#f1fa8c",
        "warning_hover": "#f7fcba",
    },
    "Esmeralda Hacker": {
        "mode": "dark",
        "bg_base": "#07110d",
        "bg_color": "#0b1913",
        "card_color": "#10241b",
        "card_alt": "#163326",
        "card_border": "#244d3a",
        "fg_color": "#d8f3dc",
        "fg_muted": "#95d5b2",
        "accent_color": "#40c057",
        "accent_hover": "#69db7c",
        "accent_fg": "#07110d",
        "success_color": "#51cf66",
        "success_hover": "#8ce99a",
        "danger_color": "#ff6b6b",
        "danger_hover": "#ff8787",
        "warning_color": "#ffd43b",
        "warning_hover": "#ffe066",
    },
    "Atardecer Anime": {
        "mode": "dark",
        "bg_base": "#17111a",
        "bg_color": "#211726",
        "card_color": "#2c1e33",
        "card_alt": "#392742",
        "card_border": "#573b66",
        "fg_color": "#fceef5",
        "fg_muted": "#d4b2d8",
        "accent_color": "#ff9e64",
        "accent_hover": "#ffbc91",
        "accent_fg": "#17111a",
        "success_color": "#73daca",
        "success_hover": "#9ae8dc",
        "danger_color": "#ff5d73",
        "danger_hover": "#ff8596",
        "warning_color": "#ffd166",
        "warning_hover": "#ffe29a",
    },
    "Sakura Claro": {
        "mode": "light",
        "bg_base": "#ffffff",
        "bg_color": "#fff0f5",
        "card_color": "#fff8fb",
        "card_alt": "#fce4ec",
        "card_border": "#f3bfd0",
        "fg_color": "#3d2230",
        "fg_muted": "#7d4f63",
        "accent_color": "#e91e63",
        "accent_hover": "#f06292",
        "accent_fg": "#ffffff",
        "success_color": "#2e7d32",
        "success_hover": "#43a047",
        "danger_color": "#d32f2f",
        "danger_hover": "#e53935",
        "warning_color": "#f59e0b",
        "warning_hover": "#fbbf24",
    },
    "Blanco Minimal": {
        "mode": "light",
        "bg_base": "#ffffff",
        "bg_color": "#f1f5f9",
        "card_color": "#ffffff",
        "card_alt": "#e2e8f0",
        "card_border": "#cbd5e1",
        "fg_color": "#0f172a",
        "fg_muted": "#475569",
        "accent_color": "#2563eb",
        "accent_hover": "#3b82f6",
        "accent_fg": "#ffffff",
        "success_color": "#16a34a",
        "success_hover": "#22c55e",
        "danger_color": "#dc2626",
        "danger_hover": "#ef4444",
        "warning_color": "#d97706",
        "warning_hover": "#f59e0b",
    },
}


def _hex_to_rgb(hex_color):
    h = (hex_color or "").strip().lstrip("#")
    if len(h) != 6:
        return (137, 180, 250)
    try:
        return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return (137, 180, 250)


def _rgb_to_hex(rgb):
    return "#{:02x}{:02x}{:02x}".format(*(max(0, min(255, int(v))) for v in rgb))


def compute_contrast_fg(hex_color):
    """Devuelve '#11111b' o '#ffffff' según la luminancia para garantizar legibilidad."""
    r, g, b = _hex_to_rgb(hex_color)
    luminance = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
    return "#11111b" if luminance > 0.56 else "#ffffff"


def lighten_hex(hex_color, factor=0.18):
    r, g, b = _hex_to_rgb(hex_color)
    return _rgb_to_hex((r + (255 - r) * factor, g + (255 - g) * factor, b + (255 - b) * factor))


def get_theme_names():
    """Devuelve la lista ordenada de nombres de temas disponibles."""
    return list(THEMES.keys())


def get_theme(theme_name=DEFAULT_THEME_NAME, custom_accent=None):
    """Obtiene una copia del diccionario de paleta para un tema, con acento personalizado opcional."""
    palette = deepcopy(THEMES.get(theme_name, THEMES[DEFAULT_THEME_NAME]))
    if custom_accent and isinstance(custom_accent, str) and custom_accent.startswith("#") and len(custom_accent) == 7:
        palette["accent_color"] = custom_accent
        palette["accent_hover"] = lighten_hex(custom_accent, 0.2)
        palette["accent_fg"] = compute_contrast_fg(custom_accent)
    return palette
