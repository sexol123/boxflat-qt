import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import yaml

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["BOXFLAT_UI"] = "qt"
os.environ["BOXFLAT_FLATPAK_EDITION"] = "false"

from boxflat.ui_qt.app import MyApp
from boxflat.ui_qt.i18n import (
    LANGUAGE_CODES,
    SUPPORTED_LANGUAGES,
    detect_system_language,
    get_active_language,
    load_translations,
    normalize_language_code,
    set_active_language,
    tr,
)

ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = str(ROOT / "data")


class TestQtI18n(unittest.TestCase):
    def tearDown(self) -> None:
        set_active_language("en", DATA_PATH)

    def test_all_translation_files_share_same_non_empty_keys(self):
        expected_langs = ("de", "fr", "es", "it", "ru", "uk")
        dictionaries: dict[str, dict[str, str]] = {}
        for lang in expected_langs:
            self.assertIn(lang, SUPPORTED_LANGUAGES)
            path = ROOT / "data" / "i18n" / f"{lang}.yml"
            self.assertTrue(path.is_file(), f"Missing translation file: {path}")
            loaded = load_translations(lang, DATA_PATH)
            self.assertTrue(loaded, f"Translation file is empty: {path}")
            raw = yaml.safe_load(path.read_text(encoding="utf-8"))
            self.assertEqual(set(loaded.keys()), set(raw.keys()))
            dictionaries[lang] = loaded

        base_keys = set(dictionaries["de"].keys())
        for lang, data in dictionaries.items():
            self.assertEqual(set(data.keys()), base_keys, f"Key mismatch in {lang}.yml")
            for k, v in data.items():
                self.assertTrue(v.strip(), f"Empty translation for {k!r} in {lang}.yml")

    def test_normalize_and_system_detection(self):
        self.assertEqual(normalize_language_code(None), "auto")
        self.assertEqual(normalize_language_code(0), "auto")
        self.assertEqual(normalize_language_code(2), "de")
        self.assertEqual(normalize_language_code("uk_UA.UTF-8"), "uk")
        self.assertEqual(normalize_language_code("fr-FR"), "fr")

        with mock.patch.dict(os.environ, {"LC_ALL": "uk_UA.UTF-8", "LANG": "en_US.UTF-8"}, clear=False):
            self.assertEqual(detect_system_language(), "uk")

        with mock.patch.dict(os.environ, {"LC_ALL": "de_DE.UTF-8"}, clear=False):
            self.assertEqual(detect_system_language(), "de")

    def test_translated_app_switches_panels_and_persists_language_setting(self):
        with tempfile.TemporaryDirectory() as cfg:
            from boxflat.settings_handler import SettingsHandler

            SettingsHandler(cfg).write_setting("uk", "language")
            app = MyApp(
                DATA_PATH,
                cfg,
                dry_run=True,
                custom=False,
                autostart=False,
                demo=True,
                enable_tray=False,
            )
            try:
                self.assertEqual(get_active_language(), "uk")
                win = app.on_activate()
                self.assertIsNotNone(win)

                # Translated sidebar labels still route to the right panels via boxflatPanelKey
                self.assertEqual(app._panels["Home"].button.text(), tr("Home"))
                self.assertEqual(app._panels["About"].button.text(), tr("About"))
                self.assertIs(win._about_button, app._panels["About"].button)
                self.assertEqual(tr("Limit = 360°"), "Ліміт = 360°")
                self.assertEqual(tr("Key Combination Settings"), "Налаштування комбінацій клавіш")
                self.assertEqual(tr("Include Devices"), "Включити пристрої")

                app._panels["Pedals"].button.click()
                self.assertIs(app._stack.currentWidget(), app._panels["Pedals"].content)
                app._panels["About"].button.click()
                self.assertIs(app._stack.currentWidget(), app._panels["About"].content)

                # Language selector in Other updates saved language setting
                other = app._panels["Other"]
                lang_rows = [
                    r
                    for g in other._groups
                    for r in g._rows
                    if hasattr(r, "get_title") and r.get_title() == tr("Language")
                ]
                self.assertEqual(len(lang_rows), 1)
                lang_row = lang_rows[0]
                self.assertEqual(lang_row.get_value(), LANGUAGE_CODES.index("uk"))

                lang_row._combo.setCurrentIndex(LANGUAGE_CODES.index("de"))
                self.assertEqual(app._settings.read_setting("language"), "de")
                self.assertEqual(get_active_language(), "de")
            finally:
                app._shutdown()


if __name__ == "__main__":
    unittest.main()
