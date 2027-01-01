from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import yaml

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("BOXFLAT_UI", "qt")
os.environ.setdefault("BOXFLAT_FLATPAK_EDITION", "false")

from PyQt6.QtWidgets import QApplication

from boxflat.connection_manager import MozaConnectionManager
from boxflat.preset_handler import MozaPresetHandler
from boxflat.settings_handler import SettingsHandler
import boxflat.ui_qt.app  # noqa: F401  # installs Qt/Gtk shims

from boxflat.panels.presets import PresetSettings


_APP: QApplication | None = None


def _ensure_app() -> QApplication:
    global _APP
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    _APP = app
    return app


def _write_preset(
    presets_dir: Path,
    name: str,
    *,
    is_default: bool = False,
    linked_process: str = "",
) -> None:
    payload = {
        "BoxflatPresetVersion": "1",
        "is-default": is_default,
        "linked-process": linked_process,
        "base": {"base-limit": 900},
    }
    (presets_dir / f"{name}.yml").write_text(yaml.safe_dump(payload), encoding="utf-8")


class TestPresetPersistence(unittest.TestCase):
    def setUp(self) -> None:
        _ensure_app()
        os.environ["BOXFLAT_UI"] = "qt"

    def _make_panel(self, config_dir: Path) -> tuple[PresetSettings, SettingsHandler]:
        settings = SettingsHandler(str(config_dir))
        serial_path = str(Path(__file__).resolve().parents[1] / "data" / "serial.yml")
        cm = MozaConnectionManager(serial_path, dry_run=True)
        hpattern = mock.MagicMock()
        stalks = mock.MagicMock()
        desc = mock.MagicMock()
        desc.get_description.return_value = {}
        panel = PresetSettings(
            lambda _t: None,
            cm,
            settings,
            hpattern,
            stalks,
            description_handler=desc,
        )
        return panel, settings

    def test_handle_preset_save_clears_substring_named_default(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            config_dir = Path(tmp)
            presets_dir = config_dir / "presets"
            presets_dir.mkdir(parents=True, exist_ok=True)
            _write_preset(presets_dir, "Moza R3 - ETS2", is_default=True)
            _write_preset(presets_dir, "ETS2", is_default=True)

            panel, _settings = self._make_panel(config_dir)
            panel._handle_preset_save("ETS2.yml")

            self.assertEqual(panel._default_preset, "ETS2")
            pm = MozaPresetHandler(None)
            pm.set_path(str(presets_dir))
            pm.set_name("Moza R3 - ETS2.yml")
            self.assertFalse(pm.is_default())
            pm.set_name("ETS2.yml")
            self.assertTrue(pm.is_default())

    def test_manual_preset_load_persists_last_preset_across_restart(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            config_dir = Path(tmp)
            presets_dir = config_dir / "presets"
            presets_dir.mkdir(parents=True, exist_ok=True)
            _write_preset(presets_dir, "Default", is_default=True)
            _write_preset(presets_dir, "Drift")
            _write_preset(presets_dir, "ACC")

            panel, settings = self._make_panel(config_dir)
            panel._application = mock.MagicMock()
            with mock.patch.object(panel, "show_toast"), mock.patch("boxflat.panels.presets.sleep"):
                panel._load_preset("Drift.yml")
                self.assertEqual(settings.read_setting("last-preset"), "Drift")

                # Automatic game switch or default fallback must not clobber last-preset
                panel._load_preset("ACC", automatic=True)
                self.assertEqual(settings.read_setting("last-preset"), "Drift")
                panel._load_preset("Default", default=True)
                self.assertEqual(settings.read_setting("last-preset"), "Drift")

            # Simulated restart: new PresetsSettings reads saved last-preset
            restarted_panel, _ = self._make_panel(config_dir)
            self.assertEqual(restarted_panel._active_preset_name, "Drift")

            with mock.patch.object(restarted_panel, "_load_preset") as load_mock:
                restarted_panel._load_startup_preset(delay=0)
                load_mock.assert_called_once_with("Drift", default=True)

    def test_handle_preset_save_clears_duplicate_linked_process(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            config_dir = Path(tmp)
            presets_dir = config_dir / "presets"
            presets_dir.mkdir(parents=True, exist_ok=True)
            _write_preset(presets_dir, "Moza R3 - ETS2", linked_process="eurotrucks2")
            _write_preset(presets_dir, "R3-ETS2+ATS", linked_process="eurotrucks2")
            _write_preset(presets_dir, "R3-ETS2+ATS-2026", linked_process="eurotrucks2")

            panel, _settings = self._make_panel(config_dir)
            panel._application = mock.MagicMock()
            # Even before saving, observer must subscribe only one preset per process
            with mock.patch("boxflat.panels.presets.sleep"), mock.patch(
                "boxflat.preset_handler.MozaPresetHandler.load_preset"
            ) as load_mock:
                panel._observer._dispatch("eurotrucks2")
                self.assertEqual(load_mock.call_count, 1)

            panel._handle_preset_save("R3-ETS2+ATS.yml")

            pm = MozaPresetHandler(None)
            pm.set_path(str(presets_dir))
            pm.set_name("Moza R3 - ETS2.yml")
            self.assertEqual(pm.get_linked_process(), "")
            pm.set_name("R3-ETS2+ATS-2026.yml")
            self.assertEqual(pm.get_linked_process(), "")
            pm.set_name("R3-ETS2+ATS.yml")
            self.assertEqual(pm.get_linked_process(), "eurotrucks2")
            with mock.patch("boxflat.panels.presets.sleep"), mock.patch(
                "boxflat.preset_handler.MozaPresetHandler.load_preset"
            ) as load_mock:
                panel._observer._dispatch("eurotrucks2")
                self.assertEqual(load_mock.call_count, 1)
                self.assertEqual(panel._active_preset_name, "R3-ETS2+ATS")

    def test_tray_presets_respect_active_base_and_game_filters(self) -> None:
        from PyQt6.QtWidgets import QMenu
        from boxflat.ui_qt.app import MyApp

        with tempfile.TemporaryDirectory() as tmp:
            config_dir = Path(tmp)
            presets_dir = config_dir / "presets"
            presets_dir.mkdir(parents=True, exist_ok=True)
            _write_preset(presets_dir, "R3-ACC")
            _write_preset(presets_dir, "R3-ETS2+ATS")
            _write_preset(presets_dir, "R5-ETS2+ATS-2026")

            panel, _settings = self._make_panel(config_dir)
            self.assertEqual(
                panel.get_filtered_preset_names(),
                ["R3-ACC", "R3-ETS2+ATS", "R5-ETS2+ATS-2026"],
            )

            panel._on_base_filter_changed(panel._base_filter_options.index("R3"))
            self.assertEqual(panel.get_filtered_preset_names(), ["R3-ACC", "R3-ETS2+ATS"])

            panel._on_game_filter_changed(panel._game_filter_options.index("ETS2 / ATS"))
            self.assertEqual(panel.get_filtered_preset_names(), ["R3-ETS2+ATS"])

            # Verify MyApp.refresh_tray_presets populates tray menu with filtered names only
            fake_app = mock.MagicMock(spec=MyApp)
            fake_app._settings = _settings
            fake_app._panels = {"Presets": panel}
            fake_app._active_preset = None
            fake_app._tray_presets_menu = QMenu()
            fake_app._tray_presets_action = mock.MagicMock()
            fake_app._tray_presets_sep = mock.MagicMock()
            MyApp.refresh_tray_presets(fake_app)
            tray_items = [act.text() for act in fake_app._tray_presets_menu.actions()]
            self.assertEqual(tray_items, ["R3-ETS2+ATS"])


if __name__ == "__main__":
    unittest.main()
