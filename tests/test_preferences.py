"""
tests/test_preferences.py — Unit tests for preference persistence and theme presets.
"""
import os
import tempfile
import unittest

from preferences import DEFAULTS, load_preferences, save_preferences
from theme import COLOR_THEMES, Theme, get_color_theme, set_color_theme


class TestPreferences(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._path = os.path.join(self._tmp.name, "preferences.json")

    def tearDown(self):
        set_color_theme("Deep Obsidian")
        self._tmp.cleanup()

    def test_missing_file_returns_defaults(self):
        self.assertEqual(load_preferences(self._path), DEFAULTS)

    def test_save_and_reload(self):
        save_preferences({"font_preset": 1, "color_theme": "Forest"}, path=self._path)
        loaded = load_preferences(self._path)
        self.assertEqual(loaded["font_preset"], 1)
        self.assertEqual(loaded["color_theme"], "Forest")

    def test_corrupt_json_falls_back_to_defaults(self):
        with open(self._path, "w", encoding="utf-8") as fh:
            fh.write("{not valid json")
        self.assertEqual(load_preferences(self._path), DEFAULTS)

    def test_color_theme_switching(self):
        for name, palette in COLOR_THEMES.items():
            active = set_color_theme(name)
            self.assertEqual(active, name)
            self.assertEqual(get_color_theme(), name)
            self.assertEqual(Theme.ACCENT, palette["ACCENT"])

        # Unknown theme falls back cleanly
        self.assertEqual(set_color_theme("NonExistentTheme"), "Deep Obsidian")


if __name__ == "__main__":
    unittest.main()
