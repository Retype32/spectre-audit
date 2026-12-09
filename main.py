"""
main.py — entry point for Spectre v2.0.

Run with:
    python main.py

Optional dependencies:
    pip install -r requirements.txt

xlrd is only needed to read legacy .xls files (used by the External Reports
scanner and Automation Process 2 database when those are saved as .xls).
The app runs without it but skips .xls files where xlsx is not available.
"""
import logging
import sys
import traceback

from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication, QMessageBox

from config import APP_VERSION, setup_logging
from main_window import MainWindow
from preferences import load_preferences
from theme import Theme, build_qss, set_color_theme, set_font_preset


def main():
    setup_logging()

    prefs = load_preferences()
    set_font_preset(int(prefs.get("font_preset", 4)))
    set_color_theme(str(prefs.get("color_theme", "Deep Obsidian")))

    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(build_qss())

    # Tighten default Qt palette to make sure popups (combo lists, tooltips)
    # use our colors even where QSS doesn't reach.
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

    win = MainWindow()
    win.show()
    logging.info(f"{APP_VERSION} ready")
    sys.exit(app.exec())


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        traceback.print_exc()
        try:
            QMessageBox.critical(None, "Fatal Error", f"Spectre failed to start:\n\n{e}")
        except Exception:
            pass
        sys.exit(1)
