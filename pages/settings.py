"""
pages/settings.py — Settings page (persisted typography and color theme preferences).
"""
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import (
    QApplication, QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget
)

import theme as _theme
from preferences import load_preferences, save_preferences
from theme import COLOR_THEMES, FONT_PRESETS, Theme, build_qss, get_color_theme, set_color_theme, set_font_preset


def _section_label(text):
    lbl = QLabel(text)
    lbl.setStyleSheet(
        f"color:{Theme.TXT_DIM}; font-size:9.5px; font-weight:700; letter-spacing:2px;"
    )
    return lbl


def _divider():
    d = QFrame()
    d.setFixedHeight(1)
    d.setStyleSheet(f"background:{Theme.BORDER_S};")
    return d


def apply_app_palette(app: QApplication) -> None:
    """Refresh Qt application palette to match current Theme colors."""
    pal = app.palette()
    pal.setColor(QPalette.Window, QColor(Theme.BG))
    pal.setColor(QPalette.Base, QColor(Theme.ELEVATED))
    pal.setColor(QPalette.Text, QColor(Theme.TXT))
    pal.setColor(QPalette.WindowText, QColor(Theme.TXT))
    pal.setColor(QPalette.Button, QColor(Theme.ELEVATED))
    pal.setColor(QPalette.ButtonText, QColor(Theme.TXT))
    pal.setColor(QPalette.Highlight, QColor(Theme.ACCENT))
    pal.setColor(QPalette.HighlightedText, QColor("white"))
    pal.setColor(QPalette.ToolTipBase, QColor(Theme.ELEVATED))
    pal.setColor(QPalette.ToolTipText, QColor(Theme.TXT))
    app.setPalette(pal)


class SettingsPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._build()

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        inner = QWidget()
        inner.setStyleSheet("background: transparent;")
        root = QVBoxLayout(inner)
        root.setContentsMargins(40, 36, 40, 36)
        root.setSpacing(28)
        root.setAlignment(Qt.AlignTop)

        scroll.setWidget(inner)
        outer.addWidget(scroll)

        heading = QLabel("Settings")
        heading.setStyleSheet(
            f"color:{Theme.TXT}; font-size:22px; font-weight:700; letter-spacing:0.2px;"
        )
        root.addWidget(heading)

        sub = QLabel("Appearance & display preferences (saved automatically)")
        sub.setStyleSheet(f"color:{Theme.TXT_3}; font-size:13px; margin-top:-16px;")
        root.addWidget(sub)

        root.addWidget(_section_label("TYPOGRAPHY"))
        root.addWidget(self._build_font_card())

        root.addWidget(_section_label("COLOR THEME"))
        root.addWidget(self._build_theme_card())

        root.addStretch()

    def _build_font_card(self):
        card = QFrame()
        card.setObjectName("card_font")
        card.setStyleSheet(
            f"QFrame#card_font {{"
            f"  background:{Theme.SURFACE}; border:1px solid {Theme.BORDER_S}; border-radius:8px;"
            f"}}"
        )
        lay = QVBoxLayout(card)
        lay.setContentsMargins(24, 20, 24, 24)
        lay.setSpacing(16)

        title = QLabel("Interface Font")
        title.setStyleSheet(f"color:{Theme.TXT}; font-size:14px; font-weight:600;")
        lay.addWidget(title)

        desc = QLabel(
            "Selects the typeface used across all UI elements. "
            "Table cells and numeric data automatically use the paired monospace variant."
        )
        desc.setStyleSheet(f"color:{Theme.TXT_3}; font-size:12px;")
        desc.setWordWrap(True)
        lay.addWidget(desc)

        lay.addWidget(_divider())

        grid = QHBoxLayout()
        grid.setSpacing(10)
        grid.setAlignment(Qt.AlignLeft)
        self._font_btns = []

        for i, preset in enumerate(FONT_PRESETS):
            tile = self._make_font_tile(i, preset)
            grid.addWidget(tile)
            self._font_btns.append(tile)

        hint = QLabel(
            "Tip: install missing fonts from fonts.google.com for the best result. "
            "Fallback system fonts are used automatically if not installed."
        )
        hint.setStyleSheet(f"color:{Theme.TXT_DIM}; font-size:11px;")
        hint.setWordWrap(True)
        lay.addWidget(hint)

        grid.addStretch()
        lay.addLayout(grid)

        self._font_info = QLabel()
        self._refresh_font_info()
        self._font_info.setStyleSheet(
            f"color:{Theme.TXT_3}; font-size:11px; font-family: monospace; "
            f"background:{Theme.ELEVATED}; border-radius:5px; padding:8px 14px;"
        )
        lay.addWidget(self._font_info)

        return card

    def _make_font_tile(self, idx, preset):
        active = idx == _theme._active_preset_idx
        fallback = preset.get("fallback", "").split(",")[0].strip()
        subtitle = preset["display"] if preset["display"] != preset["name"] else fallback
        btn = QPushButton(f"{preset['name']}\n{subtitle}")
        btn.setCheckable(True)
        btn.setChecked(active)
        btn.setFixedSize(112, 68)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setStyleSheet(self._font_tile_style(active))
        btn.clicked.connect(lambda _=False, i=idx: self._apply_font(i))
        return btn

    def _font_tile_style(self, active):
        if active:
            return (
                f"QPushButton {{"
                f"  background:{Theme.SELECTED}; color:{Theme.ACCENT};"
                f"  border:1.5px solid {Theme.ACCENT}; border-radius:7px;"
                f"  font-size:12px; font-weight:700; padding:6px 10px; text-align:left;"
                f"}}"
                f"QPushButton:hover {{ background:{Theme.SELECTED}; }}"
            )
        return (
            f"QPushButton {{"
            f"  background:{Theme.ELEVATED}; color:{Theme.TXT_2};"
            f"  border:1px solid {Theme.BORDER}; border-radius:7px;"
            f"  font-size:12px; font-weight:500; padding:6px 10px; text-align:left;"
            f"}}"
            f"QPushButton:hover {{"
            f"  background:{Theme.HOVER}; color:{Theme.TXT}; border-color:{Theme.TXT_3};"
            f"}}"
        )

    def _apply_font(self, idx):
        set_font_preset(idx)
        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(build_qss())
        for i, btn in enumerate(self._font_btns):
            btn.setStyleSheet(self._font_tile_style(i == idx))
            btn.setChecked(i == idx)
        self._refresh_font_info()
        prefs = load_preferences()
        prefs["font_preset"] = idx
        save_preferences(prefs)

    def _refresh_font_info(self):
        fp = _theme.get_font_preset()
        self._font_info.setText(
            f"Active: {fp['display']}   ·   Mono: {fp['mono'].split(',')[0].strip()}   ·   Fallback: {fp['fallback'].split(',')[0].strip()}"
        )

    def _build_theme_card(self):
        card = QFrame()
        card.setObjectName("card_theme")
        card.setStyleSheet(
            f"QFrame#card_theme {{"
            f"  background:{Theme.SURFACE}; border:1px solid {Theme.BORDER_S}; border-radius:8px;"
            f"}}"
        )
        lay = QVBoxLayout(card)
        lay.setContentsMargins(24, 20, 24, 24)
        lay.setSpacing(16)

        title = QLabel("Color Theme")
        title.setStyleSheet(f"color:{Theme.TXT}; font-size:14px; font-weight:600;")
        lay.addWidget(title)

        self._theme_desc = QLabel(
            f"Select a dark-mode color palette. Active theme: {get_color_theme()}."
        )
        self._theme_desc.setStyleSheet(f"color:{Theme.TXT_3}; font-size:12px;")
        self._theme_desc.setWordWrap(True)
        lay.addWidget(self._theme_desc)

        lay.addWidget(_divider())

        tiles_row = QHBoxLayout()
        tiles_row.setSpacing(10)
        tiles_row.setAlignment(Qt.AlignLeft)

        self._theme_btns = {}
        active_name = get_color_theme()
        for name, palette in COLOR_THEMES.items():
            accent = palette["ACCENT"]
            tile = self._make_theme_tile(name, accent, name == active_name)
            tiles_row.addWidget(tile)
            self._theme_btns[name] = (tile, accent)

        tiles_row.addStretch()
        lay.addLayout(tiles_row)

        note = QLabel("Preferences are saved automatically and restored on next launch.")
        note.setStyleSheet(f"color:{Theme.TXT_DIM}; font-size:11px;")
        lay.addWidget(note)

        return card

    def _theme_tile_style(self, accent_color, active):
        if active:
            return (
                f"QPushButton {{"
                f"  background:{Theme.SELECTED}; color:{accent_color};"
                f"  border:1.5px solid {accent_color}; border-radius:7px;"
                f"  font-size:12px; font-weight:700; padding:6px 10px;"
                f"}}"
                f"QPushButton:hover {{ background:{Theme.SELECTED}; }}"
            )
        return (
            f"QPushButton {{"
            f"  background:{Theme.ELEVATED}; color:{Theme.TXT_2};"
            f"  border:1px solid {Theme.BORDER}; border-radius:7px;"
            f"  font-size:12px; font-weight:500; padding:6px 10px;"
            f"}}"
            f"QPushButton:hover {{"
            f"  background:{Theme.HOVER}; color:{Theme.TXT}; border-color:{accent_color};"
            f"}}"
        )

    def _make_theme_tile(self, name, accent_color, active):
        btn = QPushButton(name)
        btn.setCheckable(True)
        btn.setChecked(active)
        btn.setFixedSize(128, 52)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setStyleSheet(self._theme_tile_style(accent_color, active))
        btn.clicked.connect(lambda _=False, n=name: self._apply_theme(n))
        return btn

    def _apply_theme(self, name):
        active = set_color_theme(name)
        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(build_qss())
            apply_app_palette(app)
        for tname, (btn, accent) in self._theme_btns.items():
            is_active = tname == active
            btn.setChecked(is_active)
            btn.setStyleSheet(self._theme_tile_style(accent, is_active))
        self._theme_desc.setText(f"Select a dark-mode color palette. Active theme: {active}.")
        prefs = load_preferences()
        prefs["color_theme"] = active
        save_preferences(prefs)
