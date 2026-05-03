"""
Auto dark/light theme system with professional QSS styling.
Detects Windows theme via darkdetect, provides full QSS for all widgets.
"""

import darkdetect


def is_dark_mode() -> bool:
    """Detect if Windows is using dark theme."""
    try:
        return darkdetect.isDark() or False
    except Exception:
        return True  # default to dark


# ─── Color Palettes ────────────────────────────────────────────

DARK = {
    "bg":           "#1a1a2e",
    "bg_alt":       "#16213e",
    "surface":      "#252545",
    "surface_hover": "#2e2e52",
    "surface_pressed": "#1f1f3a",
    "border":       "#3a3a5c",
    "border_focus": "#0078d4",
    "text":         "#e0e0e0",
    "text_dim":     "#8888aa",
    "text_disabled": "#555577",
    "accent":       "#0078d4",
    "accent_hover": "#1a8aed",
    "accent_pressed": "#005fa3",
    "accent_text":  "#ffffff",
    "danger":       "#e74c3c",
    "success":      "#2ecc71",
    "warning":      "#f39c12",
    "highlight":    "rgba(255, 255, 0, 80)",
    "selection":    "rgba(0, 120, 212, 60)",
    "toolbar_bg":   "#1e1e3a",
    "scrollbar":    "#3a3a5c",
    "scrollbar_hover": "#4a4a6c",
    "tooltip_bg":   "#2d2d4d",
    "tooltip_text": "#e0e0e0",
    "input_bg":     "#1e1e38",
    "tab_active":   "#252545",
    "tab_inactive": "#1a1a2e",
    "menu_bg":      "#252545",
    "menu_hover":   "#0078d4",
}

LIGHT = {
    "bg":           "#f5f5f5",
    "bg_alt":       "#eaeaea",
    "surface":      "#ffffff",
    "surface_hover": "#e8e8e8",
    "surface_pressed": "#d8d8d8",
    "border":       "#d0d0d0",
    "border_focus": "#0078d4",
    "text":         "#1a1a1a",
    "text_dim":     "#666666",
    "text_disabled": "#aaaaaa",
    "accent":       "#0078d4",
    "accent_hover": "#1a8aed",
    "accent_pressed": "#005fa3",
    "accent_text":  "#ffffff",
    "danger":       "#e74c3c",
    "success":      "#27ae60",
    "warning":      "#e67e22",
    "highlight":    "rgba(255, 255, 0, 100)",
    "selection":    "rgba(0, 120, 212, 40)",
    "toolbar_bg":   "#e8e8e8",
    "scrollbar":    "#c0c0c0",
    "scrollbar_hover": "#a0a0a0",
    "tooltip_bg":   "#333333",
    "tooltip_text": "#ffffff",
    "input_bg":     "#ffffff",
    "tab_active":   "#ffffff",
    "tab_inactive": "#e8e8e8",
    "menu_bg":      "#ffffff",
    "menu_hover":   "#0078d4",
}


def get_palette() -> dict:
    """Return the appropriate palette based on system theme."""
    return DARK if is_dark_mode() else LIGHT


# ─── QSS Stylesheet Generator ──────────────────────────────────

def generate_stylesheet(p: dict) -> str:
    """Generate comprehensive QSS stylesheet from a color palette."""
    return f"""
    /* ═══ Global ═══ */
    QWidget {{
        background-color: {p["bg"]};
        color: {p["text"]};
        font-family: "Segoe UI", "Inter", sans-serif;
        font-size: 13px;
    }}

    /* ═══ Main Window ═══ */
    QMainWindow {{
        background-color: {p["bg"]};
    }}
    QDialog {{
        background-color: {p["bg"]};
    }}

    /* ═══ Labels ═══ */
    QLabel {{
        background: transparent;
        padding: 2px;
    }}
    QLabel[heading="true"] {{
        font-size: 15px;
        font-weight: 600;
        color: {p["text"]};
    }}
    QLabel[dim="true"] {{
        color: {p["text_dim"]};
        font-size: 11px;
    }}

    /* ═══ Push Buttons ═══ */
    QPushButton {{
        background-color: {p["surface"]};
        color: {p["text"]};
        border: 1px solid {p["border"]};
        border-radius: 6px;
        padding: 6px 16px;
        font-weight: 500;
        min-height: 28px;
    }}
    QPushButton:hover {{
        background-color: {p["surface_hover"]};
        border-color: {p["border_focus"]};
    }}
    QPushButton:pressed {{
        background-color: {p["surface_pressed"]};
    }}
    QPushButton:disabled {{
        color: {p["text_disabled"]};
        border-color: {p["border"]};
    }}
    QPushButton[accent="true"] {{
        background-color: {p["accent"]};
        color: {p["accent_text"]};
        border: none;
        font-weight: 600;
    }}
    QPushButton[accent="true"]:hover {{
        background-color: {p["accent_hover"]};
    }}
    QPushButton[accent="true"]:pressed {{
        background-color: {p["accent_pressed"]};
    }}
    QPushButton[danger="true"] {{
        background-color: {p["danger"]};
        color: white;
        border: none;
    }}

    /* ═══ Tool Buttons (toolbar) ═══ */
    QToolButton {{
        background-color: transparent;
        color: {p["text"]};
        border: 1px solid transparent;
        border-radius: 6px;
        padding: 6px 10px;
        font-size: 13px;
    }}
    QToolButton:hover {{
        background-color: {p["surface_hover"]};
        border-color: {p["border"]};
    }}
    QToolButton:pressed {{
        background-color: {p["surface_pressed"]};
    }}
    QToolButton:checked {{
        background-color: {p["accent"]};
        color: {p["accent_text"]};
        border-color: {p["accent"]};
    }}
    QToolButton:checked:hover {{
        background-color: {p["accent_hover"]};
    }}

    /* ═══ Toolbar ═══ */
    QToolBar {{
        background-color: {p["toolbar_bg"]};
        border: none;
        border-bottom: 1px solid {p["border"]};
        padding: 4px 8px;
        spacing: 4px;
    }}
    QToolBar::separator {{
        width: 1px;
        background-color: {p["border"]};
        margin: 4px 6px;
    }}

    /* ═══ Line Edit ═══ */
    QLineEdit {{
        background-color: {p["input_bg"]};
        color: {p["text"]};
        border: 1px solid {p["border"]};
        border-radius: 6px;
        padding: 6px 10px;
        selection-background-color: {p["accent"]};
        selection-color: {p["accent_text"]};
    }}
    QLineEdit:focus {{
        border-color: {p["border_focus"]};
    }}
    QLineEdit:disabled {{
        color: {p["text_disabled"]};
    }}
    QLineEdit[readOnly="true"] {{
        background-color: {p["surface"]};
    }}

    /* ═══ Combo Box ═══ */
    QComboBox {{
        background-color: {p["input_bg"]};
        color: {p["text"]};
        border: 1px solid {p["border"]};
        border-radius: 6px;
        padding: 6px 10px;
        min-height: 20px;
    }}
    QComboBox:hover {{
        border-color: {p["border_focus"]};
    }}
    QComboBox::drop-down {{
        border: none;
        width: 24px;
    }}
    QComboBox::down-arrow {{
        image: none;
        border-left: 4px solid transparent;
        border-right: 4px solid transparent;
        border-top: 5px solid {p["text_dim"]};
        margin-right: 8px;
    }}
    QComboBox QAbstractItemView {{
        background-color: {p["menu_bg"]};
        color: {p["text"]};
        border: 1px solid {p["border"]};
        border-radius: 4px;
        selection-background-color: {p["accent"]};
        selection-color: {p["accent_text"]};
        padding: 4px;
    }}

    /* ═══ Spin Box ═══ */
    QSpinBox {{
        background-color: {p["input_bg"]};
        color: {p["text"]};
        border: 1px solid {p["border"]};
        border-radius: 6px;
        padding: 4px 8px;
    }}
    QSpinBox:focus {{
        border-color: {p["border_focus"]};
    }}

    /* ═══ Check Box ═══ */
    QCheckBox {{
        spacing: 8px;
        background: transparent;
    }}
    QCheckBox::indicator {{
        width: 18px;
        height: 18px;
        border-radius: 4px;
        border: 2px solid {p["border"]};
        background-color: {p["input_bg"]};
    }}
    QCheckBox::indicator:hover {{
        border-color: {p["border_focus"]};
    }}
    QCheckBox::indicator:checked {{
        background-color: {p["accent"]};
        border-color: {p["accent"]};
        image: none;
    }}

    /* ═══ Tab Widget ═══ */
    QTabWidget::pane {{
        border: 1px solid {p["border"]};
        border-radius: 6px;
        background-color: {p["surface"]};
        padding: 12px;
    }}
    QTabBar::tab {{
        background-color: {p["tab_inactive"]};
        color: {p["text_dim"]};
        border: 1px solid {p["border"]};
        border-bottom: none;
        border-top-left-radius: 6px;
        border-top-right-radius: 6px;
        padding: 8px 20px;
        margin-right: 2px;
        font-weight: 500;
    }}
    QTabBar::tab:selected {{
        background-color: {p["tab_active"]};
        color: {p["text"]};
        border-bottom: 2px solid {p["accent"]};
    }}
    QTabBar::tab:hover:!selected {{
        background-color: {p["surface_hover"]};
        color: {p["text"]};
    }}

    /* ═══ Scroll Area / Scroll Bar ═══ */
    QScrollArea {{
        border: none;
        background: transparent;
    }}
    QScrollBar:vertical {{
        background-color: transparent;
        width: 10px;
        margin: 0;
    }}
    QScrollBar::handle:vertical {{
        background-color: {p["scrollbar"]};
        border-radius: 5px;
        min-height: 30px;
    }}
    QScrollBar::handle:vertical:hover {{
        background-color: {p["scrollbar_hover"]};
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0;
    }}
    QScrollBar:horizontal {{
        background-color: transparent;
        height: 10px;
        margin: 0;
    }}
    QScrollBar::handle:horizontal {{
        background-color: {p["scrollbar"]};
        border-radius: 5px;
        min-width: 30px;
    }}
    QScrollBar::handle:horizontal:hover {{
        background-color: {p["scrollbar_hover"]};
    }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
        width: 0;
    }}

    /* ═══ Group Box ═══ */
    QGroupBox {{
        background-color: {p["surface"]};
        border: 1px solid {p["border"]};
        border-radius: 8px;
        margin-top: 12px;
        padding: 16px 12px 12px;
        font-weight: 600;
    }}
    QGroupBox::title {{
        subcontrol-origin: margin;
        left: 12px;
        padding: 0 6px;
        color: {p["text"]};
    }}

    /* ═══ Menu (Context / Tray) ═══ */
    QMenu {{
        background-color: {p["menu_bg"]};
        border: 1px solid {p["border"]};
        border-radius: 8px;
        padding: 6px;
    }}
    QMenu::item {{
        padding: 8px 32px 8px 16px;
        border-radius: 4px;
        margin: 1px 4px;
    }}
    QMenu::item:selected {{
        background-color: {p["menu_hover"]};
        color: {p["accent_text"]};
    }}
    QMenu::separator {{
        height: 1px;
        background-color: {p["border"]};
        margin: 4px 8px;
    }}

    /* ═══ Tooltip ═══ */
    QToolTip {{
        background-color: {p["tooltip_bg"]};
        color: {p["tooltip_text"]};
        border: 1px solid {p["border"]};
        border-radius: 4px;
        padding: 6px 10px;
        font-size: 12px;
    }}

    /* ═══ Status Bar ═══ */
    QStatusBar {{
        background-color: {p["toolbar_bg"]};
        color: {p["text_dim"]};
        border-top: 1px solid {p["border"]};
        padding: 2px 8px;
        font-size: 11px;
    }}

    /* ═══ Slider ═══ */
    QSlider::groove:horizontal {{
        height: 4px;
        background-color: {p["border"]};
        border-radius: 2px;
    }}
    QSlider::handle:horizontal {{
        background-color: {p["accent"]};
        width: 16px;
        height: 16px;
        margin: -6px 0;
        border-radius: 8px;
    }}
    QSlider::handle:horizontal:hover {{
        background-color: {p["accent_hover"]};
    }}
    """


def get_stylesheet() -> str:
    """Get the complete stylesheet for the current system theme."""
    return generate_stylesheet(get_palette())
