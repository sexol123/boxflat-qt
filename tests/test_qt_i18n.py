import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import yaml
from PyQt6.QtWidgets import QPushButton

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
    translation_available,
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

    def test_translation_availability_detects_missing_or_empty_dictionary(self):
        self.assertTrue(translation_available("ru", DATA_PATH))
        self.assertTrue(translation_available("en", DATA_PATH))
        with mock.patch("boxflat.ui_qt.i18n.load_translations", return_value={}):
            self.assertFalse(translation_available("ru", DATA_PATH))

    def test_new_languages_are_available_with_incomplete_translation_warning(self):
        for lang in ("pl", "pt", "nl", "ro", "el", "zh"):
            with self.subTest(lang=lang):
                loaded = load_translations(lang, DATA_PATH)
                self.assertGreaterEqual(len(loaded), 25)
                self.assertTrue(all(value.strip() for value in loaded.values()))
                self.assertFalse(translation_available(lang, DATA_PATH))
        self.assertEqual(normalize_language_code("zh_CN.UTF-8"), "zh")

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
                tray_rows = [
                    r
                    for g in other._groups
                    for r in g._rows
                    if hasattr(r, "get_title") and r.get_title() == tr("Tray icon")
                ]
                self.assertEqual(len(tray_rows), 1)
                tray_row = tray_rows[0]
                self.assertEqual(lang_row.get_value(), LANGUAGE_CODES.index("uk"))

                lang_row._combo.setCurrentIndex(LANGUAGE_CODES.index("de"))
                self.assertEqual(app._settings.read_setting("language"), "de")
                self.assertEqual(get_active_language(), "de")
                banner = app._panels["Other"]._language_restart_banner
                self.assertIsNotNone(banner)
                self.assertFalse(banner.isHidden())
                self.assertEqual(
                    app._panels["Other"]._language_restart_message.text(),
                    tr("Apply the selected language now?"),
                )
                self.assertEqual(
                    app._panels["Other"]._language_restart_button.text(), tr("Apply now")
                )
                self.assertIs(banner.parentWidget(), app._panels["Other"]._current_group._card)
                app._qt_app.processEvents()
                self.assertEqual(banner.width(), lang_row.width())
                settings_group = next(
                    group for group in app._panels["Other"]._groups if banner in group._rows
                )
                settings_rows = settings_group._rows
                self.assertEqual(
                    settings_rows.index(banner),
                    settings_rows.index(lang_row) + 1,
                )
                self.assertIs(settings_rows[settings_rows.index(banner) + 1], tray_row)

                # The inline banner stays available while switching panels.
                app._panels["Pedals"].button.click()
                self.assertIs(app._stack.currentWidget(), app._panels["Pedals"].content)
                self.assertFalse(banner.isHidden())

                later = next(
                    button for button in banner.findChildren(QPushButton)
                    if button.objectName() == "BoxflatLanguageLater"
                )
                later.click()
                self.assertTrue(banner.isHidden())

                with mock.patch.object(app, "restart_for_language") as restart_app:
                    banner.show()
                    restart = next(
                        button for button in banner.findChildren(QPushButton)
                        if button.objectName() == "BoxflatLanguageRestart"
                    )
                    restart.click()
                    restart_app.assert_called_once_with()
            finally:
                app._shutdown()

            # The choice is persisted immediately. A later launch applies it
            # without restoring or showing the old in-memory restart popup.
            relaunched = MyApp(
                DATA_PATH,
                cfg,
                dry_run=True,
                custom=False,
                autostart=False,
                demo=True,
                enable_tray=False,
            )
            try:
                self.assertEqual(get_active_language(), "de")
                relaunched.on_activate()
                self.assertTrue(relaunched._panels["Other"]._language_restart_banner.isHidden())
            finally:
                relaunched._shutdown()


if __name__ == "__main__":
    unittest.main()
