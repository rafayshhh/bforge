"""Desktop theme styling and UI design system for BForge.

Derived exclusively from the BForge logo color palette: deep obsidian-violet
surfaces, electric violet primary accents, and crisp lavender-white ink.
"""

import os
import platform
from typing import Dict, Optional
from PySide6.QtGui import QFont

from app.core.config import get_theme_mode

# --- Design Tokens: BForge Obsidian & Electric Violet Palette (from logo) ---
DARK_PALETTE: Dict[str, str] = {
    "BG_APP": "#080010",           # Deep obsidian-violet canvas (logo background)
    "BG_SURFACE": "#130826",       # Elevated dark violet surface for cards & editors
    "BG_PANEL": "#0E041C",         # Deep violet-black panels, sidebars & status bar
    "BG_HEADER": "#080018",        # Top application chrome
    "BG_HOVER": "#211240",         # Soft violet hover on buttons and list items
    "BG_ACTIVE": "#2C1854",        # Pressed/selected states
    "BG_INPUT": "#0A0216",         # Deep obsidian form fields
    "BG_INPUT_HOVER": "#160A2B",   # Input hover tint
    "BG_ELEVATED": "#1A0D32",      # Menus, popovers, and dialogs
    "ACCENT": "#6828F8",           # Electric Violet (logo corner, pen ring & stroke)
    "ACCENT_HOVER": "#7830F8",
    "ACCENT_PRESSED": "#581ED8",
    "ACCENT_LIGHT": "#201046",
    "ACCENT_BORDER": "#8038F8",
    "NAVY_INK": "#A088F0",         # Soft periwinkle-violet
    "FOREST_INK": "#B0A0F8",       # Bright lavender accent
    "SUCCESS": "#4ADE80",
    "SUCCESS_BG": "#0B291A",
    "SUCCESS_BORDER": "#166534",
    "WARNING": "#FBBF24",
    "WARNING_BG": "#2A1F0A",
    "WARNING_BORDER": "#92400E",
    "ERROR": "#F87171",
    "ERROR_BG": "#2C0E14",
    "ERROR_BORDER": "#991B1B",
    "INFO": "#C8B8F8",
    "INFO_BG": "#1B1038",
    "INFO_BORDER": "#6048A0",
    "TEXT_PRIMARY": "#F0E8F8",     # Soft lavender-white (logo document face)
    "TEXT_SECONDARY": "#C8B8F8",   # Light periwinkle
    "TEXT_MUTED": "#7868B0",       # Muted slate-violet
    "TEXT_INVERTED": "#F8F0F8",    # Crisp lavender-white for accented buttons
    "BORDER_SUBTLE": "#1E1236",
    "BORDER_DEFAULT": "#2E1E4E",
    "BORDER_HOVER": "#6048A0",
    "BORDER_FOCUS": "#6828F8",
}

# --- Light Mode: Lavender Paper & Electric Violet Palette (from logo) ---
LIGHT_PALETTE: Dict[str, str] = {
    "BG_APP": "#F6F2FF",           # Soft lavender-paper canvas
    "BG_SURFACE": "#FFFFFF",       # Crisp white document surface
    "BG_PANEL": "#EDE6FC",         # Subtle lavender sidebar & status bar
    "BG_HEADER": "#E9E0FB",        # Top application chrome
    "BG_HOVER": "#E2D6FA",         # Soft violet hover
    "BG_ACTIVE": "#D4C2F8",        # Selected state
    "BG_INPUT": "#FFFFFF",         # Clean white input fields
    "BG_INPUT_HOVER": "#FAF7FF",
    "BG_ELEVATED": "#FFFFFF",
    "ACCENT": "#6828F8",           # Electric Violet (shared logo signature)
    "ACCENT_HOVER": "#581ED8",
    "ACCENT_PRESSED": "#4A14C0",
    "ACCENT_LIGHT": "#EDE6FF",
    "ACCENT_BORDER": "#7830F8",
    "NAVY_INK": "#4E3496",
    "FOREST_INK": "#5B3CB8",
    "SUCCESS": "#15803D",
    "SUCCESS_BG": "#DCFCE7",
    "SUCCESS_BORDER": "#86EFAC",
    "WARNING": "#B45309",
    "WARNING_BG": "#FEF3C7",
    "WARNING_BORDER": "#FCD34D",
    "ERROR": "#B91C1C",
    "ERROR_BG": "#FEE2E2",
    "ERROR_BORDER": "#FCA5A5",
    "INFO": "#5B3CB8",
    "INFO_BG": "#EDE6FF",
    "INFO_BORDER": "#C4B5FD",
    "TEXT_PRIMARY": "#180A2E",     # Deep obsidian-violet ink
    "TEXT_SECONDARY": "#4A3575",   # Rich plum-violet
    "TEXT_MUTED": "#6E5B99",       # Muted slate-violet
    "TEXT_INVERTED": "#FFFFFF",    # Crisp white on electric violet buttons
    "BORDER_SUBTLE": "#E5DCF7",
    "BORDER_DEFAULT": "#D5C8F2",
    "BORDER_HOVER": "#9E84D8",
    "BORDER_FOCUS": "#6828F8",
}

_CURRENT_THEME: str = get_theme_mode()


def get_current_theme() -> str:
    """Returns the currently active theme name ('dark' or 'light')."""
    return _CURRENT_THEME


def get_palette(mode: Optional[str] = None) -> Dict[str, str]:
    """Returns the active color token dictionary for 'dark' or 'light' mode."""
    chosen = (mode or _CURRENT_THEME or "dark").lower().strip()
    return dict(LIGHT_PALETTE if chosen == "light" else DARK_PALETTE)


def _sync_module_tokens(mode: str) -> None:
    global _CURRENT_THEME
    _CURRENT_THEME = "light" if mode == "light" else "dark"
    palette = get_palette(_CURRENT_THEME)
    g = globals()
    for k, v in palette.items():
        g[k] = v


# Initialize module-level color constants from configured theme
BG_APP = DARK_PALETTE["BG_APP"]
BG_SURFACE = DARK_PALETTE["BG_SURFACE"]
BG_PANEL = DARK_PALETTE["BG_PANEL"]
BG_HEADER = DARK_PALETTE["BG_HEADER"]
BG_HOVER = DARK_PALETTE["BG_HOVER"]
BG_ACTIVE = DARK_PALETTE["BG_ACTIVE"]
BG_INPUT = DARK_PALETTE["BG_INPUT"]
BG_INPUT_HOVER = DARK_PALETTE["BG_INPUT_HOVER"]
BG_ELEVATED = DARK_PALETTE["BG_ELEVATED"]
ACCENT = DARK_PALETTE["ACCENT"]
ACCENT_HOVER = DARK_PALETTE["ACCENT_HOVER"]
ACCENT_PRESSED = DARK_PALETTE["ACCENT_PRESSED"]
ACCENT_LIGHT = DARK_PALETTE["ACCENT_LIGHT"]
ACCENT_BORDER = DARK_PALETTE["ACCENT_BORDER"]
NAVY_INK = DARK_PALETTE["NAVY_INK"]
FOREST_INK = DARK_PALETTE["FOREST_INK"]
SUCCESS = DARK_PALETTE["SUCCESS"]
SUCCESS_BG = DARK_PALETTE["SUCCESS_BG"]
SUCCESS_BORDER = DARK_PALETTE["SUCCESS_BORDER"]
WARNING = DARK_PALETTE["WARNING"]
WARNING_BG = DARK_PALETTE["WARNING_BG"]
WARNING_BORDER = DARK_PALETTE["WARNING_BORDER"]
ERROR = DARK_PALETTE["ERROR"]
ERROR_BG = DARK_PALETTE["ERROR_BG"]
ERROR_BORDER = DARK_PALETTE["ERROR_BORDER"]
INFO = DARK_PALETTE["INFO"]
INFO_BG = DARK_PALETTE["INFO_BG"]
INFO_BORDER = DARK_PALETTE["INFO_BORDER"]
TEXT_PRIMARY = DARK_PALETTE["TEXT_PRIMARY"]
TEXT_SECONDARY = DARK_PALETTE["TEXT_SECONDARY"]
TEXT_MUTED = DARK_PALETTE["TEXT_MUTED"]
TEXT_INVERTED = DARK_PALETTE["TEXT_INVERTED"]
BORDER_SUBTLE = DARK_PALETTE["BORDER_SUBTLE"]
BORDER_DEFAULT = DARK_PALETTE["BORDER_DEFAULT"]
BORDER_HOVER = DARK_PALETTE["BORDER_HOVER"]
BORDER_FOCUS = DARK_PALETTE["BORDER_FOCUS"]
_sync_module_tokens(_CURRENT_THEME)

# Typography Fonts
FONT_UI = "Segoe UI" if platform.system() == "Windows" else "sans-serif"
FONT_SERIF = "Georgia" if platform.system() == "Windows" else "Charter, serif"
FONT_MONO = "Consolas" if platform.system() == "Windows" else "monospace"


def get_preview_html_styles(font_size: int = 15, mode: Optional[str] = None) -> str:
    """Returns CSS rules for rendering the live publication preview in HTML."""
    p = get_palette(mode)
    return f"""
    <style>
        body {{
            font-family: {FONT_SERIF};
            font-size: {font_size}px;
            line-height: 1.74;
            color: {p['TEXT_PRIMARY']};
            background-color: {p['BG_SURFACE']};
            margin: 0;
            padding: 24px 32px;
            max-width: 760px;
        }}
        h1, h2, h3, h4, h5, h6 {{
            font-family: {FONT_SERIF};
            color: {TEXT_PRIMARY};
            font-weight: 700;
            line-height: 1.3;
            margin-top: 1.6em;
            margin-bottom: 0.5em;
        }}
        h1 {{ font-size: 26px; border-bottom: 1px solid {BORDER_DEFAULT}; padding-bottom: 8px; }}
        h2 {{ font-size: 21px; }}
        h3 {{ font-size: 17px; }}
        p {{
            margin-top: 0;
            margin-bottom: 1.2em;
        }}
        blockquote {{
            margin: 1.4em 0;
            padding: 8px 18px;
            border-left: 3px solid {ACCENT};
            background-color: {BG_APP};
            color: {TEXT_SECONDARY};
            font-style: italic;
        }}
        code {{
            font-family: {FONT_MONO};
            font-size: 13px;
            background-color: {BG_PANEL};
            border: 1px solid {BORDER_DEFAULT};
            border-radius: 4px;
            padding: 2px 6px;
            color: {ACCENT};
        }}
        pre {{
            background-color: {BG_PANEL};
            border: 1px solid {BORDER_DEFAULT};
            border-radius: 6px;
            padding: 14px;
            overflow-x: auto;
            font-family: {FONT_MONO};
            font-size: 13px;
            line-height: 1.5;
            color: {TEXT_PRIMARY};
        }}
        pre code {{
            border: none;
            padding: 0;
            background-color: transparent;
            color: inherit;
        }}
        table {{
            border-collapse: collapse;
            width: 100%;
            margin: 1.4em 0;
        }}
        th, td {{
            border: 1px solid {BORDER_DEFAULT};
            padding: 8px 12px;
            text-align: left;
        }}
        th {{
            background-color: {BG_PANEL};
            font-weight: 600;
            color: {TEXT_PRIMARY};
        }}
        a {{
            color: {TEXT_SECONDARY};
            text-decoration: underline;
        }}
        ul, ol {{
            margin-top: 0;
            margin-bottom: 1.2em;
            padding-left: 24px;
        }}
        li {{
            margin-bottom: 0.4em;
        }}
        hr {{
            border: none;
            border-top: 1px solid {BORDER_DEFAULT};
            margin: 2em 0;
        }}
    </style>
    """


def apply_theme(app, mode: Optional[str] = None) -> None:
    """Applies the BForge Logo Palette (Dark Obsidian or Light Lavender Paper) to QApplication."""
    target_mode = (mode or os.getenv("APP_THEME") or _CURRENT_THEME or "dark").lower().strip()
    _sync_module_tokens(target_mode)
    default_font = QFont(FONT_UI, 11)
    app.setFont(default_font)

    stylesheet = f"""
    /* --- Base Application Canvas --- */
    QWidget {{
        background-color: {BG_APP};
        color: {TEXT_PRIMARY};
        font-family: "{FONT_UI}";
        font-size: 14px;
        selection-background-color: {ACCENT_LIGHT};
        selection-color: {ACCENT};
    }}

    QLabel {{
        background-color: transparent;
        border: none;
    }}

    /* --- Root Window & Elevated Panes --- */
    QMainWindow {{
        background-color: {BG_APP};
    }}

    QDialog {{
        background-color: {BG_SURFACE};
        border: 1px solid {BORDER_DEFAULT};
        border-radius: 6px;
    }}

    /* --- Top Navigation Bar & Chrome --- */
    #topHeaderBar {{
        background-color: {BG_HEADER};
        border-bottom: 1px solid {BORDER_DEFAULT};
    }}

    /* --- Navigation Tabs --- */
    #navTabBtn {{
        background-color: transparent;
        border: none;
        border-bottom: 2px solid transparent;
        border-radius: 0px;
        color: {TEXT_SECONDARY};
        font-size: 13px;
        font-weight: 500;
        padding: 0 14px;
        height: 48px;
    }}
    #navTabBtn:hover {{
        background-color: {BG_HOVER};
        color: {TEXT_PRIMARY};
    }}
    #navTabBtn:checked {{
        background-color: transparent;
        color: {ACCENT};
        font-weight: 600;
        border-bottom: 2px solid {ACCENT};
    }}

    /* --- Lists (Projects, Articles, Resources) --- */
    QListWidget {{
        background-color: {BG_SURFACE};
        border: 1px solid {BORDER_DEFAULT};
        border-radius: 6px;
        outline: none;
        padding: 4px;
    }}
    QListWidget::item {{
        padding: 8px 10px;
        border-radius: 4px;
        margin: 1px 2px;
        color: {TEXT_PRIMARY};
        font-size: 13px;
        border: 1px solid transparent;
    }}
    QListWidget::item:selected {{
        background-color: {ACCENT_LIGHT};
        color: {ACCENT};
        font-weight: 600;
        border-color: {ACCENT_BORDER};
    }}
    QListWidget::item:hover:!selected {{
        background-color: {BG_HOVER};
        color: {TEXT_PRIMARY};
    }}

    /* --- Standard Push Buttons --- */
    QPushButton {{
        background-color: {BG_SURFACE};
        border: 1px solid {BORDER_DEFAULT};
        border-radius: 5px;
        padding: 6px 14px;
        color: {TEXT_PRIMARY};
        font-size: 13px;
        font-weight: 500;
    }}
    QPushButton:hover {{
        background-color: {BG_HOVER};
        border-color: {BORDER_HOVER};
        color: {TEXT_PRIMARY};
    }}
    QPushButton:pressed {{
        background-color: {BG_ACTIVE};
    }}
    QPushButton:disabled {{
        background-color: {BG_PANEL};
        border-color: {BORDER_SUBTLE};
        color: {TEXT_MUTED};
    }}

    /* Primary Accent Button (Terracotta Editorial) */
    QPushButton#primaryBtn {{
        background-color: {ACCENT};
        border: 1px solid {ACCENT};
        color: {TEXT_INVERTED};
        font-weight: 600;
    }}
    QPushButton#primaryBtn:hover {{
        background-color: {ACCENT_HOVER};
        border-color: {ACCENT_HOVER};
    }}
    QPushButton#primaryBtn:pressed {{
        background-color: {ACCENT_PRESSED};
    }}
    QPushButton#primaryBtn:disabled {{
        background-color: {BORDER_DEFAULT};
        border-color: {BORDER_DEFAULT};
        color: {TEXT_MUTED};
    }}

    /* Ghost / Minimal Toolbar Button */
    QPushButton#ghostBtn {{
        background-color: transparent;
        border: 1px solid transparent;
        color: {TEXT_SECONDARY};
    }}
    QPushButton#ghostBtn:hover {{
        background-color: {BG_HOVER};
        border-color: {BORDER_SUBTLE};
        color: {TEXT_PRIMARY};
    }}
    QPushButton#ghostBtn:checked {{
        background-color: {ACCENT_LIGHT};
        border-color: {ACCENT_BORDER};
        color: {ACCENT};
        font-weight: 600;
    }}

    /* Danger Button */
    QPushButton#dangerBtn {{
        background-color: {BG_SURFACE};
        border: 1px solid {ERROR_BORDER};
        color: {ERROR};
    }}
    QPushButton#dangerBtn:hover {{
        background-color: {ERROR_BG};
        border-color: {ERROR};
    }}
    QPushButton#dangerBtn:pressed {{
        background-color: {ERROR_BORDER};
    }}

    /* --- Form Controls: Inputs & ComboBoxes --- */
    QLineEdit, QTextEdit, QPlainTextEdit {{
        background-color: {BG_INPUT};
        border: 1px solid {BORDER_DEFAULT};
        border-radius: 5px;
        padding: 6px 10px;
        color: {TEXT_PRIMARY};
        font-size: 13px;
    }}
    QLineEdit:hover, QTextEdit:hover, QPlainTextEdit:hover {{
        border-color: {BORDER_HOVER};
    }}
    QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus {{
        border: 1px solid {BORDER_FOCUS};
        background-color: {BG_SURFACE};
    }}
    QLineEdit:disabled, QTextEdit:disabled, QPlainTextEdit:disabled {{
        background-color: {BG_PANEL};
        color: {TEXT_MUTED};
    }}

    QComboBox {{
        background-color: {BG_SURFACE};
        border: 1px solid {BORDER_DEFAULT};
        border-radius: 5px;
        padding: 5px 10px;
        color: {TEXT_PRIMARY};
        font-size: 13px;
        min-height: 24px;
    }}
    QComboBox:hover {{
        border-color: {BORDER_HOVER};
    }}
    QComboBox:focus {{
        border-color: {BORDER_FOCUS};
    }}
    QComboBox::drop-down {{
        subcontrol-origin: padding;
        subcontrol-position: top right;
        width: 24px;
        border-left: 1px solid {BORDER_SUBTLE};
    }}
    QComboBox QAbstractItemView {{
        background-color: {BG_SURFACE};
        border: 1px solid {BORDER_DEFAULT};
        border-radius: 4px;
        selection-background-color: {ACCENT_LIGHT};
        selection-color: {ACCENT};
        outline: none;
        padding: 4px;
    }}

    /* --- Tab Widgets --- */
    QTabWidget::pane {{
        border: 1px solid {BORDER_DEFAULT};
        border-radius: 6px;
        background-color: {BG_SURFACE};
        top: -1px;
    }}
    QTabBar::tab {{
        background-color: {BG_PANEL};
        border: 1px solid {BORDER_DEFAULT};
        border-bottom: none;
        border-top-left-radius: 5px;
        border-top-right-radius: 5px;
        padding: 7px 16px;
        margin-right: 2px;
        color: {TEXT_SECONDARY};
        font-size: 13px;
        font-weight: 500;
    }}
    QTabBar::tab:hover {{
        background-color: {BG_HOVER};
        color: {TEXT_PRIMARY};
    }}
    QTabBar::tab:selected {{
        background-color: {BG_SURFACE};
        border-color: {BORDER_DEFAULT};
        border-bottom: 1px solid {BG_SURFACE};
        color: {ACCENT};
        font-weight: 600;
    }}

    /* --- Tables --- */
    QTableWidget {{
        background-color: {BG_SURFACE};
        border: 1px solid {BORDER_DEFAULT};
        border-radius: 6px;
        gridline-color: {BORDER_SUBTLE};
        selection-background-color: {ACCENT_LIGHT};
        selection-color: {ACCENT};
    }}
    QHeaderView::section {{
        background-color: {BG_PANEL};
        border: none;
        border-right: 1px solid {BORDER_SUBTLE};
        border-bottom: 1px solid {BORDER_DEFAULT};
        padding: 8px 10px;
        font-size: 11px;
        font-weight: 700;
        color: {TEXT_SECONDARY};
        letter-spacing: 0.5px;
    }}
    QTableWidget::item {{
        padding: 6px 10px;
        color: {TEXT_PRIMARY};
    }}

    /* --- Subtle Scrollbars --- */
    QScrollBar:vertical {{
        background-color: transparent;
        width: 6px;
        margin: 0;
    }}
    QScrollBar::handle:vertical {{
        background-color: {BORDER_DEFAULT};
        border-radius: 3px;
        min-height: 24px;
    }}
    QScrollBar::handle:vertical:hover {{
        background-color: {BORDER_HOVER};
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
    }}
    QScrollBar:horizontal {{
        background-color: transparent;
        height: 6px;
        margin: 0;
    }}
    QScrollBar::handle:horizontal {{
        background-color: {BORDER_DEFAULT};
        border-radius: 3px;
        min-width: 24px;
    }}
    QScrollBar::handle:horizontal:hover {{
        background-color: {BORDER_HOVER};
    }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
        width: 0px;
    }}

    /* --- Splitters --- */
    QSplitter::handle {{
        background-color: {BORDER_SUBTLE};
    }}
    QSplitter::handle:hover {{
        background-color: {ACCENT};
    }}

    /* --- Checkboxes --- */
    QCheckBox {{
        spacing: 8px;
        color: {TEXT_PRIMARY};
        font-size: 13px;
    }}
    QCheckBox::indicator {{
        width: 16px;
        height: 16px;
        border: 1px solid {BORDER_DEFAULT};
        border-radius: 4px;
        background-color: {BG_SURFACE};
    }}
    QCheckBox::indicator:hover {{
        border-color: {BORDER_HOVER};
    }}
    QCheckBox::indicator:checked {{
        background-color: {ACCENT};
        border-color: {ACCENT};
    }}

    /* --- Status Bar --- */
    QStatusBar {{
        background-color: {BG_PANEL};
        border-top: 1px solid {BORDER_DEFAULT};
        color: {TEXT_SECONDARY};
        font-size: 12px;
        min-height: 26px;
    }}

    /* --- Progress Bar --- */
    QProgressBar {{
        background-color: {BG_PANEL};
        border: 1px solid {BORDER_DEFAULT};
        border-radius: 4px;
        height: 8px;
        text-align: center;
        font-size: 11px;
    }}
    QProgressBar::chunk {{
        background-color: {ACCENT};
        border-radius: 3px;
    }}

    /* --- Semantic Classes & Custom Labels --- */
    QLabel#h1 {{
        font-family: "{FONT_SERIF}";
        font-size: 24px;
        font-weight: 700;
        color: {TEXT_PRIMARY};
    }}
    QLabel#h2 {{
        font-family: "{FONT_SERIF}";
        font-size: 18px;
        font-weight: 700;
        color: {TEXT_PRIMARY};
    }}
    QLabel#sectionHead {{
        font-size: 12px;
        font-weight: 700;
        color: {TEXT_SECONDARY};
        letter-spacing: 0.6px;
    }}
    QLabel#subtitle {{
        font-size: 14px;
        color: {TEXT_SECONDARY};
    }}
    QLabel#caption {{
        font-size: 12px;
        color: {TEXT_MUTED};
    }}
    QPushButton#homeTileBtn {{
        background-color: {BG_SURFACE};
        border: 1px solid {BORDER_DEFAULT};
        border-radius: 14px;
        color: {TEXT_PRIMARY};
        font-size: 17px;
        font-weight: 600;
        padding: 18px 22px;
        text-align: center;
    }}
    QPushButton#homeTileBtn:hover {{
        background-color: {BG_HOVER};
        border: 2px solid {ACCENT};
        color: {TEXT_PRIMARY};
    }}
    QPushButton#homeTileBtn:pressed {{
        background-color: {BG_ACTIVE};
    }}
    QPushButton#voiceMicBtn {{
        background-color: {BG_SURFACE};
        border: 1px solid {BORDER_DEFAULT};
        border-radius: 6px;
        padding: 0 12px;
        color: {TEXT_SECONDARY};
        font-weight: 600;
    }}
    QPushButton#voiceMicBtn:hover {{
        border-color: {ACCENT};
        background-color: {BG_HOVER};
        color: {TEXT_PRIMARY};
    }}
    QPushButton#voiceMicBtn:checked {{
        background-color: {ERROR_BG};
        border-color: {ERROR};
        color: {ERROR};
    }}
    QFrame#settingsCard {{
        background-color: {BG_SURFACE};
        border: 1px solid {BORDER_DEFAULT};
        border-radius: 6px;
    }}
    QFrame#settingsCard QLabel {{
        background-color: transparent;
        border: none;
        border-radius: 0px;
    }}
    """
    app.setStyleSheet(stylesheet)
