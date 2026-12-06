"""Estilos, paletas explícitas (Modo Claro / Oscuro) y constantes visuales."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QColor, QPalette

from src.config.constants import COLOR_SCALE

_ASSETS_DIR = Path(__file__).resolve().parent / "assets"


def _ensure_arrow_icons() -> dict[str, str]:
    """Crea iconos SVG de flechas (claro/oscuro) si no existen y retorna rutas POSIX."""
    _ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    specs = {
        "down_light": ("#1E293B", "M2.5 4.2 L6 7.8 L9.5 4.2"),
        "up_light": ("#1E293B", "M2.5 7.8 L6 4.2 L9.5 7.8"),
        "down_dark": ("#F1F5F9", "M2.5 4.2 L6 7.8 L9.5 4.2"),
        "up_dark": ("#F1F5F9", "M2.5 7.8 L6 4.2 L9.5 7.8"),
    }
    paths: dict[str, str] = {}
    for key, (stroke_color, path_d) in specs.items():
        svg_file = _ASSETS_DIR / f"chevron_{key}.svg"
        if not svg_file.exists():
            svg_content = (
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 12 12">'
                f'<path d="{path_d}" fill="none" stroke="{stroke_color}" '
                'stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
                "</svg>\n"
            )
            svg_file.write_text(svg_content, encoding="utf-8")
        # Ruta POSIX obligatoria para que Qt QSS resuelva url(...) en Windows.
        paths[key] = svg_file.resolve().as_posix()
    return paths

THEME_LIGHT: str = "light"
THEME_DARK: str = "dark"

CANVAS_BG_HEX: str = "#F8FAFC"
DEFAULT_PIPE_HEX: str = "#64748B"
SELECTED_HIGHLIGHT_HEX: str = "#0284C7"
PATH_HIGHLIGHT_HEX: str = "#7C3AED"

NODE_STYLE: dict[str, dict] = {
    "source": {
        "fill": "#2563EB",
        "border": "#1E3A8A",
        "text": "#FFFFFF",
        "radius": 17.0,
    },
    "manhole": {
        "fill": "#FFFFFF",
        "border": "#334155",
        "text": "#0F172A",
        "radius": 17.0,
    },
    "sink": {
        "fill": "#0F766E",
        "border": "#134E4A",
        "text": "#FFFFFF",
        "radius": 19.0,
    },
    "storage_halo": {
        "color": "#D97706",
    },
}


def get_color_scale_items() -> tuple[dict, ...]:
    """Retorna la escala oficial de 5 niveles sin alteraciones."""
    return COLOR_SCALE


def contrast_text_hex(bg_hex: str) -> str:
    """Retorna texto oscuro sobre fondos claros y blanco sobre fondos oscuros."""
    hex_clean = bg_hex.lstrip("#")
    if len(hex_clean) != 6:
        return "#0F172A"
    r = int(hex_clean[0:2], 16)
    g = int(hex_clean[2:4], 16)
    b = int(hex_clean[4:6], 16)
    luminance = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
    return "#0F172A" if luminance > 0.50 else "#FFFFFF"


def get_canvas_colors(mode: str = THEME_LIGHT) -> dict[str, str]:
    """Retorna los colores específicos del lienzo para Modo Claro o Oscuro."""
    icons = _ensure_arrow_icons()
    arrow_down = icons["down_dark" if mode == THEME_DARK else "down_light"]
    arrow_up = icons["up_dark" if mode == THEME_DARK else "up_light"]

    if mode == THEME_DARK:
        return {
            "canvas_bg": "#0B1220",
            "manhole_fill": "#1E293B",
            "manhole_border": "#CBD5E1",
            "node_label_text": "#F8FAFC",
            "source_tag_text": "#93C5FD",
            "sink_tag_text": "#5EEAD4",
            "pipe_label_text": "#CBD5E1",
            "pipe_label_bg": "#0F172ACC",
            "default_pipe": "#94A3B8",
            "legend_bg": "#1E293B",
            "legend_text": "#F1F5F9",
            "legend_border": "#334155",
        }
    return {
        "canvas_bg": "#F8FAFC",
        "manhole_fill": "#FFFFFF",
        "manhole_border": "#334155",
        "node_label_text": "#0F172A",
        "source_tag_text": "#1E3A8A",
        "sink_tag_text": "#0F766E",
        "pipe_label_text": "#334155",
        "pipe_label_bg": "#FFFFFFCC",
        "default_pipe": "#64748B",
        "legend_bg": "#FFFFFF",
        "legend_text": "#0F172A",
        "legend_border": "#CBD5E1",
    }


def get_palette(mode: str = THEME_LIGHT) -> QPalette:
    """Construye una QPalette explícita evitando herencia del tema del SO."""
    palette = QPalette()
    icons = _ensure_arrow_icons()
    arrow_down = icons["down_dark" if mode == THEME_DARK else "down_light"]
    arrow_up = icons["up_dark" if mode == THEME_DARK else "up_light"]

    if mode == THEME_DARK:
        win = QColor("#0F172A")
        base = QColor("#1E293B")
        alt = QColor("#273549")
        text = QColor("#F1F5F9")
        btn = QColor("#334155")
        hl = QColor("#2563EB")
        hl_text = QColor("#FFFFFF")
        tip_bg = QColor("#1E293B")
        tip_fg = QColor("#F1F5F9")
        ph = QColor("#94A3B8")
    else:
        win = QColor("#F1F5F9")
        base = QColor("#FFFFFF")
        alt = QColor("#F8FAFC")
        text = QColor("#0F172A")
        btn = QColor("#E2E8F0")
        hl = QColor("#DBEAFE")
        hl_text = QColor("#0F172A")
        tip_bg = QColor("#FFFFFF")
        tip_fg = QColor("#0F172A")
        ph = QColor("#64748B")

    palette.setColor(QPalette.ColorRole.Window, win)
    palette.setColor(QPalette.ColorRole.WindowText, text)
    palette.setColor(QPalette.ColorRole.Base, base)
    palette.setColor(QPalette.ColorRole.AlternateBase, alt)
    palette.setColor(QPalette.ColorRole.Text, text)
    palette.setColor(QPalette.ColorRole.Button, btn)
    palette.setColor(QPalette.ColorRole.ButtonText, text)
    palette.setColor(QPalette.ColorRole.Highlight, hl)
    palette.setColor(QPalette.ColorRole.HighlightedText, hl_text)
    palette.setColor(QPalette.ColorRole.ToolTipBase, tip_bg)
    palette.setColor(QPalette.ColorRole.ToolTipText, tip_fg)
    palette.setColor(QPalette.ColorRole.PlaceholderText, ph)
    return palette


def get_app_stylesheet(mode: str = THEME_LIGHT) -> str:
    """Retorna la hoja QSS completa con alto contraste en ambos modos."""
    icons = _ensure_arrow_icons()
    arrow_down = icons["down_dark" if mode == THEME_DARK else "down_light"]
    arrow_up = icons["up_dark" if mode == THEME_DARK else "up_light"]

    if mode == THEME_DARK:
        bg_win = "#0F172A"
        bg_card = "#1E293B"
        bg_alt = "#273549"
        fg_main = "#F1F5F9"
        fg_sec = "#94A3B8"
        border = "#334155"
        sel_bg = "#2563EB"
        sel_fg = "#FFFFFF"
        btn_sec_bg = "#334155"
        btn_sec_hover = "#475569"
        btn_sec_fg = "#F1F5F9"
    else:
        bg_win = "#F1F5F9"
        bg_card = "#FFFFFF"
        bg_alt = "#F8FAFC"
        fg_main = "#0F172A"
        fg_sec = "#475569"
        border = "#CBD5E1"
        sel_bg = "#DBEAFE"
        sel_fg = "#0F172A"
        btn_sec_bg = "#E2E8F0"
        btn_sec_hover = "#CBD5E1"
        btn_sec_fg = "#0F172A"

    return f"""
    QMainWindow, QDialog, QMessageBox {{
        background-color: {bg_win};
        color: {fg_main};
    }}
    QWidget {{
        color: {fg_main};
    }}
    QLabel {{
        color: {fg_main};
        background-color: transparent;
    }}
    QMenuBar {{
        background-color: {bg_card};
        color: {fg_main};
        border-bottom: 1px solid {border};
    }}
    QMenuBar::item {{
        background-color: transparent;
        color: {fg_main};
        padding: 5px 10px;
    }}
    QMenuBar::item:selected {{
        background-color: {sel_bg};
        color: {sel_fg};
    }}
    QMenu {{
        background-color: {bg_card};
        color: {fg_main};
        border: 1px solid {border};
    }}
    QMenu::item {{
        background-color: {bg_card};
        color: {fg_main};
        padding: 6px 20px;
    }}
    QMenu::item:selected {{
        background-color: {sel_bg};
        color: {sel_fg};
    }}
    QGroupBox {{
        font-weight: 600;
        border: 1px solid {border};
        border-radius: 6px;
        margin-top: 10px;
        padding-top: 10px;
        background-color: {bg_card};
        color: {fg_main};
    }}
    QGroupBox::title {{
        subcontrol-origin: margin;
        left: 10px;
        padding: 0 4px;
        color: {fg_main};
        background-color: {bg_card};
    }}
    QPushButton {{
        background-color: #2563EB;
        color: #FFFFFF;
        border: none;
        border-radius: 5px;
        padding: 6px 12px;
        font-weight: 500;
    }}
    QPushButton:hover {{
        background-color: #1D4ED8;
    }}
    QPushButton:pressed {{
        background-color: #1E40AF;
    }}
    QPushButton:disabled {{
        background-color: {fg_sec};
        color: {bg_card};
    }}
    QPushButton[secondary="true"] {{
        background-color: {btn_sec_bg};
        color: {btn_sec_fg};
        border: 1px solid {border};
    }}
    QPushButton[secondary="true"]:hover {{
        background-color: {btn_sec_hover};
    }}
    QComboBox, QSpinBox, QLineEdit {{
        border: 1px solid {border};
        border-radius: 4px;
        padding: 4px 26px 4px 6px;
        background-color: {bg_card};
        color: {fg_main};
    }}
    QLineEdit {{
        padding: 4px 6px;
    }}
    QComboBox::drop-down {{
        subcontrol-origin: padding;
        subcontrol-position: top right;
        width: 24px;
        border-left: 1px solid {border};
        background-color: {bg_alt};
        border-top-right-radius: 4px;
        border-bottom-right-radius: 4px;
    }}
    QComboBox::drop-down:hover {{
        background-color: {btn_sec_hover};
    }}
    QComboBox::down-arrow {{
        image: url({arrow_down});
        width: 11px;
        height: 11px;
    }}
    QSpinBox::up-button {{
        subcontrol-origin: border;
        subcontrol-position: top right;
        width: 22px;
        border-left: 1px solid {border};
        border-bottom: 1px solid {border};
        background-color: {bg_alt};
        border-top-right-radius: 4px;
    }}
    QSpinBox::up-button:hover {{
        background-color: {btn_sec_hover};
    }}
    QSpinBox::up-button:pressed {{
        background-color: {sel_bg};
    }}
    QSpinBox::up-arrow {{
        image: url({arrow_up});
        width: 9px;
        height: 9px;
    }}
    QSpinBox::down-button {{
        subcontrol-origin: border;
        subcontrol-position: bottom right;
        width: 22px;
        border-left: 1px solid {border};
        background-color: {bg_alt};
        border-bottom-right-radius: 4px;
    }}
    QSpinBox::down-button:hover {{
        background-color: {btn_sec_hover};
    }}
    QSpinBox::down-button:pressed {{
        background-color: {sel_bg};
    }}
    QSpinBox::down-arrow {{
        image: url({arrow_down});
        width: 9px;
        height: 9px;
    }}
    QComboBox QAbstractItemView {{
        background-color: {bg_card};
        color: {fg_main};
        border: 1px solid {border};
        selection-background-color: {sel_bg};
        selection-color: {sel_fg};
        outline: 0px;
    }}
    QComboBox QAbstractItemView::item {{
        background-color: {bg_card};
        color: {fg_main};
        padding: 4px 8px;
    }}
    QComboBox QAbstractItemView::item:selected {{
        background-color: {sel_bg};
        color: {sel_fg};
    }}
    QSlider::groove:horizontal {{
        height: 6px;
        background: {border};
        border-radius: 3px;
    }}
    QSlider::handle:horizontal {{
        background: #2563EB;
        width: 14px;
        margin: -4px 0;
        border-radius: 7px;
    }}
    QTableWidget {{
        background-color: {bg_card};
        color: {fg_main};
        border: 1px solid {border};
        gridline-color: {border};
        selection-background-color: {sel_bg};
        selection-color: {sel_fg};
    }}
    QTableWidget::item {{
        color: {fg_main};
        background-color: {bg_card};
    }}
    QTableWidget::item:selected {{
        background-color: {sel_bg};
        color: {sel_fg};
    }}
    QHeaderView::section {{
        background-color: {bg_alt};
        color: {fg_main};
        font-weight: 600;
        padding: 4px;
        border: none;
        border-bottom: 1px solid {border};
        border-right: 1px solid {border};
    }}
    QTableCornerButton::section {{
        background-color: {bg_alt};
        border: none;
        border-bottom: 1px solid {border};
    }}
    QStatusBar {{
        background-color: {bg_card};
        border-top: 1px solid {border};
        color: {fg_main};
    }}
    QToolTip {{
        background-color: {bg_card};
        color: {fg_main};
        border: 1px solid {border};
        padding: 4px;
    }}
    """
