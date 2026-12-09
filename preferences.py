"""
preferences.py — Pure-Python user preference persistence (JSON).

Stores UI preferences such as selected font preset and color theme
under BASE_PATH/preferences.json using atomic file writes.
"""
import json
import logging
import os
import tempfile

from config import PREFERENCES_FILE

DEFAULTS = {
    "font_preset": 4,
    "color_theme": "Deep Obsidian",
}


def load_preferences(path: str | None = None) -> dict:
    """Load saved preferences from disk, falling back to DEFAULTS."""
    target = path or PREFERENCES_FILE
    prefs = dict(DEFAULTS)
    if not os.path.exists(target):
        return prefs
    try:
        with open(target, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict):
            prefs.update(data)
    except (OSError, ValueError) as exc:
        logging.warning("load_preferences: could not read %r: %s", target, exc)
    return prefs


def save_preferences(prefs: dict, path: str | None = None) -> None:
    """Atomically persist user preferences as JSON."""
    target = path or PREFERENCES_FILE
    parent = os.path.dirname(os.path.abspath(target))
    os.makedirs(parent, exist_ok=True)
    merged = dict(DEFAULTS)
    merged.update(prefs)
    fd, tmp_path = tempfile.mkstemp(prefix=".prefs_", suffix=".tmp", dir=parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(merged, fh, indent=2)
        os.replace(tmp_path, target)
    except OSError:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
        raise
