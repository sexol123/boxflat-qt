import os
import signal
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["BOXFLAT_UI"] = "qt"
os.environ["BOXFLAT_FLATPAK_EDITION"] = "false"

from boxflat.ui_qt.app import MyApp, format_connection_status


ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = str(ROOT / "data")


class TestQtAppIntegration(unittest.TestCase):
    def test_demo_mode_loads_and_switches_all_15_panels(self):
        with tempfile.TemporaryDirectory() as cfg:
            app = MyApp(
                DATA_PATH,
                cfg,
                dry_run=True,
                custom=True,
                autostart=False,
                demo=True,
                enable_tray=False,
            )
            try:
                win = app.on_activate()
                self.assertIsNotNone(win)
                self.assertEqual(win.windowTitle(), "qBoxflat")
                self.assertEqual(len(app._panels), 15)

                # Every panel is active in demo mode and switches cleanly
                for name, panel in app._panels.items():
                    self.assertTrue(panel._active, f"Panel {name} should be active in demo mode")
                    app.switch_panel(panel.button)
                    self.assertIs(app._stack.currentWidget(), panel.content)

                # Multi-tab panel (Base) exposes a QTabBar with multiple tabs
                base_panel = app._panels["Base"]
                self.assertIsNotNone(base_panel._tab_bar)
                self.assertGreaterEqual(base_panel._tab_bar.count(), 2)

                # About lives at the bottom of the sidebar separately as a regular tab
                home_row_titles = [
                    r.get_title()
                    for g in app._panels["Home"]._groups
                    for r in g._rows
                    if hasattr(r, "get_title")
                ]
                self.assertNotIn("About", home_row_titles)
                about_panel = app._panels["About"]
                self.assertIs(win._about_button, about_panel.button)
                self.assertEqual(about_panel.button.text(), "About")
                self.assertIn(about_panel.button, win._nav_group.buttons())
                about_panel.button.click()
                self.assertIs(app._stack.currentWidget(), about_panel.content)

                # Bundled R3 ETS2 preset is seeded and listed with Load/Settings + Import controls
                presets_panel = app._panels["Presets"]
                row_titles = [
                    r.get_title()
                    for r in presets_panel._presets_list_group._rows
                    if hasattr(r, "get_title")
                ]
                self.assertIn("Preset files", row_titles)
                self.assertIn("Default", row_titles)
                self.assertIn("Moza R3 - ETS2", row_titles)

                # Banner & toast operations work cleanly
                base_panel.set_banner_title("Disconnected")
                base_panel.set_banner_label("Dismiss")
                base_panel.show_banner(True)
                self.assertFalse(base_panel._banner.isHidden())
                base_panel.hide_banner()
                self.assertTrue(base_panel._banner.isHidden())
                base_panel.show_toast("Saved", timeout=1)
                self.assertFalse(base_panel._toast_label.isHidden())

                win.close()
                saved_state = app._settings.read_setting("window_state")
                self.assertIsInstance(saved_state, dict)
                self.assertIn("width", saved_state)
                self.assertIn("height", saved_state)
            finally:
                app._shutdown()

    def test_default_mode_activates_only_core_panels_without_hardware(self):
        with tempfile.TemporaryDirectory() as cfg:
            app = MyApp(
                DATA_PATH,
                cfg,
                dry_run=True,
                custom=False,
                autostart=False,
                demo=False,
                enable_tray=False,
            )
            try:
                always_active = {"Home", "Presets", "Generic Devices", "Other", "About"}
                for name, panel in app._panels.items():
                    if name in always_active:
                        self.assertTrue(panel._active, f"{name} should be active by default")
                    else:
                        self.assertFalse(panel._active, f"{name} should be inactive without hardware")

                # Background hold/release toggles quitOnLastWindowClosed
                app.hold()
                self.assertFalse(app._qt_app.quitOnLastWindowClosed())
                app.release()
                self.assertTrue(app._qt_app.quitOnLastWindowClosed())

                # Signal handler install/restore works cleanly
                orig_sigint = signal.getsignal(signal.SIGINT)
                app._install_signal_handlers()
                self.assertIsNotNone(app._signal_timer)
                self.assertNotEqual(signal.getsignal(signal.SIGINT), orig_sigint)
                app._restore_signal_handlers()
                self.assertIsNone(app._signal_timer)
                self.assertEqual(signal.getsignal(signal.SIGINT), orig_sigint)
            finally:
                app._shutdown()

    def test_hidden_autostart_does_not_expose_sidebar_buttons_as_windows(self):
        with tempfile.TemporaryDirectory() as cfg:
            app = MyApp(
                DATA_PATH,
                cfg,
                dry_run=True,
                custom=False,
                autostart=False,
                demo=False,
                enable_tray=False,
            )
            try:
                app._settings.write_setting(1, "autostart-hidden")
                app._settings.write_setting(1, "background")
                app._autostart = True
                app._qt_app.processEvents()

                self.assertIsNone(app.on_activate())
                app._qt_app.processEvents()

                top_levels = set(app._qt_app.topLevelWidgets())
                for name, panel in app._panels.items():
                    self.assertNotIn(panel.button, top_levels, f"{name} button became a top-level window")
                    self.assertFalse(panel.button.isWindow(), f"{name} button has a window flag")
                    self.assertFalse(panel.button.isVisible(), f"{name} button is visible during hidden startup")
            finally:
                app._shutdown()

    def test_native_install_requests_sudo_but_staging_does_not(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            base = Path(temp_dir)
            fake_bin = base / "bin"
            fake_bin.mkdir()
            sudo_record = base / "sudo-args.txt"
            sudo = fake_bin / "sudo"
            sudo.write_text(
                "#!/bin/sh\nprintf '%s\\n' \"$@\" > \"$SUDO_RECORD\"\n",
                encoding="utf-8",
            )
            sudo.chmod(0o755)
            env = os.environ.copy()
            env["PATH"] = f"{fake_bin}{os.pathsep}{env.get('PATH', '')}"
            env["SUDO_RECORD"] = str(sudo_record)

            native = subprocess.run(
                ["bash", str(ROOT / "install.sh"), "--qt-only"],
                cwd=str(ROOT),
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(native.returncode, 0, native.stderr)
            sudo_args = sudo_record.read_text(encoding="utf-8").splitlines()
            self.assertEqual(sudo_args[0], "--")
            self.assertEqual(Path(sudo_args[1]), ROOT / "install.sh")
            self.assertEqual(sudo_args[2:], ["--qt-only"])

            stage = base / "stage"
            staged = subprocess.run(
                ["bash", str(ROOT / "install.sh"), "add-prefix", str(stage), "no-udev"],
                cwd=str(ROOT),
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(staged.returncode, 0, staged.stderr)
            self.assertEqual(sudo_record.read_text(encoding="utf-8").splitlines(), sudo_args)

    def test_install_script_stages_qt_only_namespaced_install_and_remove(self):
        with tempfile.TemporaryDirectory() as prefix:
            base = Path(prefix)
            # A separate upstream GTK installation must never be touched by this fork.
            legacy_gtk = base / "usr/share/boxflat"
            legacy_gtk.mkdir(parents=True)
            (legacy_gtk / "keep-gtk.txt").write_text("keep\n", encoding="utf-8")
            unrelated_bin = base / "usr/bin/other-tool"
            unrelated_bin.parent.mkdir(parents=True)
            unrelated_bin.write_text("#!/bin/sh\n", encoding="utf-8")
            legacy_icon = base / "usr/share/icons/hicolor/scalable/apps/qboxflat.svg"
            legacy_icon.parent.mkdir(parents=True)
            legacy_icon.write_text("<svg/>", encoding="utf-8")

            install_proc = subprocess.run(
                ["bash", str(ROOT / "install.sh"), "add-prefix", prefix, "no-udev"],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
            )
            self.assertEqual(install_proc.returncode, 0, install_proc.stderr)

            app_dir = base / "usr/share/qboxflat"
            expected_files = [
                "usr/bin/qboxflat",
                "usr/share/qboxflat/entrypoint.py",
                "usr/share/qboxflat/boxflat/ui_qt/app.py",
                "usr/share/qboxflat/boxflat/ui_qt/flatpak_portal.py",
                "usr/share/qboxflat/boxflat/widgets/__init__.py",
                "usr/share/qboxflat/data/version",
                "usr/share/qboxflat/data/serial.yml",
                "usr/share/qboxflat/data/descriptions.yml",
                "usr/share/qboxflat/data/autostart-qboxflat.desktop",
                "usr/share/qboxflat/data/i18n/ru.yml",
                "usr/share/qboxflat/data/i18n/uk.yml",
                "usr/share/qboxflat/data/presets/Default.yml",
                "usr/share/qboxflat/icons-qt/scalable/apps/qboxflat.svg",
                "usr/share/qboxflat/udev/99-boxflat.rules",
                "usr/share/applications/io.github.sexol123.qBoxflat.desktop",
                "usr/share/icons/hicolor/scalable/apps/io.github.sexol123.qBoxflat.svg",
                "usr/share/metainfo/io.github.sexol123.qBoxflat.metainfo.xml",
                "usr/lib/udev/rules.d/99-boxflat.rules",
                "usr/share/doc/qboxflat/LICENSE",
                "usr/share/doc/qboxflat/README.md",
                "usr/share/doc/qboxflat/README-QT.md",
            ]
            for rel in expected_files:
                self.assertTrue((base / rel).is_file(), f"Missing installed file: {rel}")
            from boxflat.ui_qt.i18n import load_translations

            self.assertEqual(
                load_translations("ru", str(app_dir / "data"))["Home"], "Главная"
            )

            wrapper = (base / "usr/bin/qboxflat").read_text(encoding="utf-8")
            self.assertIn("/usr/share/qboxflat/entrypoint.py", wrapper)
            self.assertIn("io.github.sexol123.qBoxflat", wrapper)

            forbidden_files = [
                "usr/bin/boxflat",
                "usr/share/boxflat/entrypoint.py",
                "usr/share/qboxflat/boxflat/app.py",
                "usr/share/qboxflat/boxflat/widgets/row.py",
                "usr/share/qboxflat/boxflat/widgets/switch_row.py",
                "usr/share/qboxflat/boxflat.sh",
                "usr/share/qboxflat/icons",
                "usr/share/qboxflat/screens",
                "usr/share/qboxflat/screens-qt",
                "usr/share/qboxflat/moza-protocol.md",
                "usr/share/qboxflat/data/style.css",
                "usr/share/qboxflat/data/autostart.desktop",
                "usr/share/applications/io.github.lawstorant.boxflat.desktop",
                "usr/share/metainfo/io.github.lawstorant.boxflat.metainfo.xml",
                "usr/share/icons/hicolor/scalable/apps/io.github.lawstorant.boxflat.svg",
                "usr/share/icons/hicolor/scalable/apps/qboxflat.svg",
            ]
            for rel in forbidden_files:
                self.assertFalse((base / rel).exists(), f"Forbidden file was installed: {rel}")

            self.assertEqual(list(app_dir.rglob("__pycache__")), [])
            self.assertEqual(list(app_dir.rglob("*.pyc")), [])

            remove_proc = subprocess.run(
                ["bash", str(ROOT / "install.sh"), "add-prefix", prefix, "remove"],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
            )
            self.assertEqual(remove_proc.returncode, 0, remove_proc.stderr)
            for rel in expected_files:
                self.assertFalse((base / rel).exists(), f"File was not removed: {rel}")
            self.assertFalse(app_dir.exists())
            self.assertFalse((base / "usr/share/doc/qboxflat").exists())
            self.assertTrue((legacy_gtk / "keep-gtk.txt").is_file())
            self.assertTrue(unrelated_bin.is_file())

    def test_install_script_migrates_old_qt_only_layout(self):
        with tempfile.TemporaryDirectory() as prefix:
            base = Path(prefix)
            legacy = base / "usr/share/boxflat"
            (legacy / "icons-qt/scalable/apps").mkdir(parents=True)
            (legacy / "entrypoint.py").write_text("# old qt entrypoint\n", encoding="utf-8")
            (legacy / "icons-qt/scalable/apps/qboxflat.svg").write_text("<svg/>", encoding="utf-8")
            (legacy / "data").mkdir()
            (legacy / "data/version").write_text("v1.37.2\n", encoding="utf-8")

            proc = subprocess.run(
                ["bash", str(ROOT / "install.sh"), "add-prefix", prefix, "no-udev"],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertFalse(legacy.exists(), "Legacy Qt-only tree should be migrated safely")
            self.assertTrue((base / "usr/share/qboxflat/entrypoint.py").is_file())
            self.assertTrue((base / "usr/bin/qboxflat").is_file())

    def test_install_script_preserves_classic_gtk_and_only_removes_legacy_qt_subfolder(self):
        with tempfile.TemporaryDirectory() as prefix:
            base = Path(prefix)
            (base / "usr/bin").mkdir(parents=True)
            (base / "usr/bin/boxflat").write_text("#!/bin/sh\n", encoding="utf-8")
            legacy = base / "usr/share/boxflat"
            (legacy / "icons-qt/scalable/apps").mkdir(parents=True)
            (legacy / "entrypoint.py").write_text("# classic gtk entrypoint\n", encoding="utf-8")
            (legacy / "classic-gtk.txt").write_text("keep\n", encoding="utf-8")
            (legacy / "icons-qt/scalable/apps/qboxflat.svg").write_text("<svg/>", encoding="utf-8")

            install_proc = subprocess.run(
                ["bash", str(ROOT / "install.sh"), "add-prefix", prefix, "no-udev"],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
            )
            self.assertEqual(install_proc.returncode, 0, install_proc.stderr)
            self.assertTrue((base / "usr/share/qboxflat/entrypoint.py").is_file())
            self.assertTrue((base / "usr/bin/boxflat").is_file())
            self.assertTrue((legacy / "entrypoint.py").is_file())
            self.assertTrue((legacy / "classic-gtk.txt").is_file())
            self.assertFalse((legacy / "icons-qt").exists())

            remove_proc = subprocess.run(
                ["bash", str(ROOT / "install.sh"), "add-prefix", prefix, "remove"],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
            )
            self.assertEqual(remove_proc.returncode, 0, remove_proc.stderr)
            self.assertFalse((base / "usr/share/qboxflat").exists())
            self.assertTrue((base / "usr/bin/boxflat").is_file())
            self.assertTrue((legacy / "entrypoint.py").is_file())
            self.assertTrue((legacy / "classic-gtk.txt").is_file())
            self.assertTrue((base / "usr/lib/udev/rules.d/99-boxflat.rules").is_file())

    def test_install_script_flatpak_layout_uses_prefix_root(self):
        with tempfile.TemporaryDirectory() as prefix:
            base = Path(prefix)
            install_proc = subprocess.run(
                ["bash", str(ROOT / "install.sh"), "add-prefix", prefix, "flatpak", "no-udev"],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
            )
            self.assertEqual(install_proc.returncode, 0, install_proc.stderr)
            self.assertTrue((base / "bin/qboxflat").is_file())
            self.assertTrue((base / "share/qboxflat/entrypoint.py").is_file())
            self.assertTrue((base / "share/qboxflat/data/presets/Default.yml").is_file())
            self.assertTrue((base / "share/qboxflat/data/i18n/ru.yml").is_file())
            self.assertTrue((base / "share/qboxflat/data/i18n/uk.yml").is_file())
            from boxflat.ui_qt.i18n import load_translations

            self.assertEqual(
                load_translations("uk", str(base / "share/qboxflat/data"))["Home"],
                "Головна",
            )
            self.assertTrue((base / "share/applications/io.github.sexol123.qBoxflat.desktop").is_file())
            self.assertTrue((base / "share/icons/hicolor/scalable/apps/io.github.sexol123.qBoxflat.svg").is_file())
            self.assertTrue((base / "share/metainfo/io.github.sexol123.qBoxflat.metainfo.xml").is_file())
            self.assertFalse((base / "usr").exists())
            self.assertFalse((base / "lib/udev").exists())
            self.assertFalse((base / "share/qboxflat/boxflat/app.py").exists())
            for forbidden in (
                "boxflat.sh",
                "icons",
                "screens",
                "screens-qt",
                "data/style.css",
                "data/autostart.desktop",
            ):
                self.assertFalse((base / "share/qboxflat" / forbidden).exists(), forbidden)
            self.assertEqual(list((base / "share/qboxflat").rglob("__pycache__")), [])

            remove_proc = subprocess.run(
                ["bash", str(ROOT / "install.sh"), "add-prefix", prefix, "flatpak", "remove"],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
            )
            self.assertEqual(remove_proc.returncode, 0, remove_proc.stderr)
            self.assertFalse((base / "bin/qboxflat").exists())
            self.assertFalse((base / "share/qboxflat").exists())
            self.assertFalse((base / "share/applications/io.github.sexol123.qBoxflat.desktop").exists())
            self.assertFalse(
                (base / "share/icons/hicolor/scalable/apps/io.github.sexol123.qBoxflat.svg").exists()
            )

    def test_qt_startup_never_imports_gtk_cairo_or_trayer(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            code = (
                "import os, sys\n"
                "for mod in ('gi', 'cairo', 'trayer'):\n"
                "    sys.modules[mod] = None\n"
                "os.environ['QT_QPA_PLATFORM'] = 'offscreen'\n"
                "os.environ.pop('BOXFLAT_UI', None)\n"
                "from boxflat.ui_qt.app import MyApp\n"
                "app = MyApp(sys.argv[1], sys.argv[2], True, False, False, demo=False, enable_tray=False)\n"
                "win = app.on_activate()\n"
                "assert win is not None\n"
                "assert 'boxflat.app' not in sys.modules\n"
                "assert os.environ.get('BOXFLAT_UI') == 'qt'\n"
                "app._shutdown()\n"
                "print('QT_NO_GTK_OK')\n"
            )
            env = os.environ.copy()
            env.pop("BOXFLAT_UI", None)
            env["QT_QPA_PLATFORM"] = "offscreen"
            env["PYTHONPATH"] = str(ROOT) + (
                os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else ""
            )
            result = subprocess.run(
                [sys.executable, "-c", code, DATA_PATH, tmpdir],
                cwd=str(ROOT),
                env=env,
                capture_output=True,
                text=True,
                timeout=90,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("QT_NO_GTK_OK", result.stdout)

    def test_flatpak_autostart_uses_portal_helper(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            app = MyApp(
                DATA_PATH,
                tmpdir,
                dry_run=True,
                custom=False,
                autostart=False,
                demo=False,
                enable_tray=False,
            )
            previous = os.environ.get("BOXFLAT_FLATPAK_EDITION")
            try:
                os.environ["BOXFLAT_FLATPAK_EDITION"] = "true"
                calls: list[bool] = []
                with mock.patch(
                    "boxflat.ui_qt.flatpak_portal.request_background_autostart",
                    side_effect=lambda enabled: calls.append(bool(enabled)) or True,
                ):
                    other = app._panels["Other"]
                    other._handle_autostart(1)
                    other._handle_autostart(0)
                self.assertEqual(calls, [True, False])
            finally:
                if previous is None:
                    os.environ.pop("BOXFLAT_FLATPAK_EDITION", None)
                else:
                    os.environ["BOXFLAT_FLATPAK_EDITION"] = previous
                app._shutdown()

    def test_flatpak_udev_check_scans_etc_and_usr_lib_on_host(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            app = MyApp(
                DATA_PATH,
                tmpdir,
                dry_run=True,
                custom=False,
                autostart=False,
                demo=False,
                enable_tray=False,
            )
            try:
                win = app.on_activate()
                self.assertIsNotNone(win)

                def fake_check_output(command, *_args, **_kwargs):
                    if command[-1] == "/usr/lib/udev/rules.d":
                        return b"99-boxflat.rules\n"
                    if command[-1] == "/usr/lib/udev/rules.d/99-boxflat.rules":
                        return b"rules from usr lib\n"
                    raise subprocess.CalledProcessError(1, command)

                with mock.patch(
                    "boxflat.ui_qt.app.subprocess.check_output",
                    side_effect=fake_check_output,
                ):
                    self.assertTrue(win._check_flatpak())
                    self.assertIn("rules from usr lib", win._get_installed_rules_content(True))
            finally:
                app._shutdown()

    def test_install_script_accepts_legacy_qt_only_flag(self):
        with tempfile.TemporaryDirectory() as prefix:
            proc = subprocess.run(
                ["bash", str(ROOT / "install.sh"), "--qt-only", "add-prefix", prefix, "no-udev"],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertTrue((Path(prefix) / "usr/bin/qboxflat").is_file())
            self.assertFalse((Path(prefix) / "usr/bin/boxflat").exists())

    def test_tray_menu_shows_presets_submenu_and_tracks_active_preset(self):
        with tempfile.TemporaryDirectory() as cfg:
            app = MyApp(
                DATA_PATH,
                cfg,
                dry_run=True,
                custom=False,
                autostart=False,
                demo=False,
                enable_tray=False,
            )
            try:
                presets_dir = Path(cfg) / "presets"
                (presets_dir / "ACC GT3.yml").write_text(
                    "BoxflatPresetVersion: '1'\nbase:\n  limit: 450\n",
                    encoding="utf-8",
                )

                app._build_tray_menu()
                # Single dynamic window toggle item switches between Show Window and Hide Window
                self.assertEqual(app._tray_toggle_action.text(), "Show Window")
                app.on_activate()
                self.assertEqual(app._tray_toggle_action.text(), "Hide Window")
                app.hide_window()
                self.assertEqual(app._tray_toggle_action.text(), "Show Window")
                app.show_window()
                self.assertEqual(app._tray_toggle_action.text(), "Hide Window")
                # Toggling a minimized window restores it instead of hiding it
                from PyQt6.QtCore import Qt
                app._window.setWindowState(Qt.WindowState.WindowMinimized)
                app.toggle_window()
                self.assertTrue(app._window.isVisible())
                self.assertFalse(app._window.isMinimized())
                app.hide_window()

                # Connection status starts Disconnected and transitions cleanly:
                # Disconnected (gray) -> Connecting... (yellow during initial probe) -> Connected (green)
                self.assertEqual(format_connection_status("disconnected"), "Disconnected")
                self.assertEqual(format_connection_status("connecting"), "Connecting...")
                self.assertEqual(format_connection_status("connected"), "Connected")
                def _status_dot_hex() -> str:
                    img = app._tray_status_action.icon().pixmap(16, 16).toImage()
                    return img.pixelColor(8, 8).name().lower()

                self.assertEqual(app._tray_status_action.text(), "Disconnected")
                self.assertTrue(app._tray_status_action.isEnabled())
                self.assertEqual(_status_dot_hex(), "#8c8c8c")

                app._panels["Base"].active(1)
                self.assertEqual(app.get_connection_state(), "connected")
                self.assertEqual(app._tray_status_action.text(), "Connected")
                self.assertEqual(_status_dot_hex(), "#2ecc71")

                app._panels["Pedals"].active(1)
                self.assertEqual(app._tray_status_action.text(), "Connected")

                app._panels["Base"].active(-1)
                app._panels["Pedals"].active(-1)
                self.assertEqual(app.get_connection_state(), "disconnected")
                self.assertEqual(app._tray_status_action.text(), "Disconnected")
                self.assertEqual(_status_dot_hex(), "#8c8c8c")

                # USB serial device attached -> yellow Connecting... until initial probe finishes
                from boxflat.connection_manager import MozaSerialDevice
                app._cm._initial_probe_done = False
                app._cm._serial_devices = {"base": MozaSerialDevice("base", "/dev/null")}
                app._cm._dispatch("device-connected", "base")
                self.assertEqual(app.get_connection_state(), "connecting")
                self.assertEqual(app._tray_status_action.text(), "Connecting...")
                self.assertEqual(_status_dot_hex(), "#f1c40f")

                # Once initial probe completes and panels activate -> green Connected
                app._panels["Wheel Old"].active(1)
                app._panels["Pedals"].active(1)
                self.assertEqual(app.get_connected_devices(), ["Base", "Wheel Old", "Pedals"])
                app._cm._initial_probe_done = True
                app._cm._dispatch("device-probe-done")
                self.assertEqual(app.get_connection_state(), "connected")
                self.assertEqual(app._tray_status_action.text(), "Connected")
                self.assertEqual(_status_dot_hex(), "#2ecc71")

                app._panels["Wheel Old"].active(-2)
                app._panels["Pedals"].active(-2)
                app._cm._serial_devices = {}
                app._cm._initial_probe_done = False
                app._cm._dispatch("device-disconnected", "base")
                self.assertEqual(app.get_connection_state(), "disconnected")
                self.assertEqual(app._tray_status_action.text(), "Disconnected")

                # Receiving base-limit immediately re-enables the Wheelbase card on Home
                home_panel = app._panels["Home"]
                home_panel._wheelbase_group.set_active(-1)
                self.assertFalse(home_panel._wheelbase_group.isEnabled())
                home_panel._get_rotation_limit(720)
                self.assertTrue(home_panel._wheelbase_group.isEnabled())

                self.assertTrue(app._tray_presets_action.isVisible())
                actions = app._tray_presets_menu.actions()
                expected_presets = sorted(
                    {"ACC GT3", *(p.stem for p in (ROOT / "data" / "presets").glob("*.yml"))}
                )
                self.assertEqual([a.text() for a in actions], expected_presets)
                self.assertTrue(all(a.isCheckable() for a in actions))
                # Bundled Default preset is automatically marked active initially
                initial_checked = [a.text() for a in actions if a.isChecked()]
                self.assertEqual(initial_checked, ["Default"])

                # Activating a preset via tray marks it active and checked
                app.activate_preset("Moza R3 - ETS2")
                self.assertEqual(app._active_preset, "Moza R3 - ETS2")
                checked = [a.text() for a in app._tray_presets_menu.actions() if a.isChecked()]
                self.assertEqual(checked, ["Moza R3 - ETS2"])

                # Loading another preset from the panel updates the tray checkmark too
                app._panels["Presets"].list_presets()
                app._panels["Presets"]._load_preset("ACC GT3.yml")
                app._qt_app.processEvents()
                checked = [a.text() for a in app._tray_presets_menu.actions() if a.isChecked()]
                self.assertEqual(checked, ["ACC GT3"])
                load_states = {name: btn.isEnabled() for name, btn in app._panels["Presets"]._preset_load_buttons}
                self.assertFalse(load_states["ACC GT3"])
                self.assertTrue(load_states["Default"])

                # Base and Game filters hide non-matching preset rows in-place
                presets_panel = app._panels["Presets"]
                presets_panel._on_base_filter_changed(presets_panel._base_filter_options.index("R16"))
                self.assertEqual(app._settings.read_setting("presets-filter-base"), "R16")
                visible_r16 = [
                    row._title_label.text()
                    for row, _b, _g in presets_panel._preset_filter_rows
                    if not row.isHidden()
                ]
                self.assertEqual(visible_r16, ["R16-ETS2+ATS-2026"])
                presets_panel._on_game_filter_changed(presets_panel._game_filter_options.index("iRacing"))
                self.assertEqual(app._settings.read_setting("presets-filter-game"), "iRacing")
                visible_empty = [
                    row._title_label.text()
                    for row, _b, _g in presets_panel._preset_filter_rows
                    if not row.isHidden()
                ]
                self.assertEqual(visible_empty, [])
                self.assertFalse(presets_panel._empty_filter_row.isHidden())
                presets_panel._on_base_filter_changed(0)
                presets_panel._on_game_filter_changed(0)

                # Removing all presets hides the Presets submenu cleanly
                for f in presets_dir.glob("*.yml"):
                    f.unlink()
                app._panels["Presets"].list_presets()
                self.assertFalse(app._tray_presets_action.isVisible())
                self.assertIsNone(app._active_preset)

                # Teardown clears tray menu and status action cleanly
                app._teardown_tray()
                self.assertIsNone(app._tray_menu)
                self.assertIsNone(app._tray_status_action)
            finally:
                app._shutdown()

    def test_single_instance_blocks_duplicate_launch(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cfg = str(Path(tmpdir) / "cfg")
            sock = str(Path(tmpdir) / "boxflat.sock")
            first = MyApp(
                DATA_PATH,
                cfg,
                dry_run=True,
                custom=False,
                autostart=False,
                demo=False,
                enable_tray=False,
                single_instance=True,
                instance_socket=sock,
            )
            try:
                self.assertFalse(first._already_running)
                second = MyApp(
                    DATA_PATH,
                    cfg,
                    dry_run=True,
                    custom=False,
                    autostart=False,
                    demo=False,
                    enable_tray=False,
                    single_instance=True,
                    instance_socket=sock,
                )
                self.assertTrue(second._already_running)
                self.assertEqual(second.run(), 0)
            finally:
                first._shutdown()
                self.assertFalse(Path(sock).exists())

    def test_qt_autostart_replaces_conflicting_gtk_autostart(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            fake_home = Path(tmpdir) / "home"
            autostart_dir = fake_home / ".config" / "autostart"
            autostart_dir.mkdir(parents=True)
            gtk_entry = autostart_dir / "boxflat.desktop"
            qt_entry = autostart_dir / "qboxflat.desktop"
            gtk_entry.write_text("[Desktop Entry]\nExec=boxflat --autostart\n", encoding="utf-8")

            prev_home = os.environ.get("HOME")
            os.environ["HOME"] = str(fake_home)
            try:
                app = MyApp(
                    DATA_PATH,
                    str(Path(tmpdir) / "cfg"),
                    dry_run=True,
                    custom=False,
                    autostart=False,
                    demo=False,
                    enable_tray=False,
                )
                try:
                    other = app._panels["Other"]
                    other._autostart_native(True)
                    self.assertTrue(qt_entry.is_file())
                    self.assertFalse(gtk_entry.exists())
                    self.assertIn("qboxflat --autostart", qt_entry.read_text(encoding="utf-8"))

                    other._autostart_native(False)
                    self.assertFalse(qt_entry.exists())
                finally:
                    app._shutdown()
            finally:
                if prev_home is None:
                    os.environ.pop("HOME", None)
                else:
                    os.environ["HOME"] = prev_home

    def test_quit_does_not_emit_background_notification_and_stops_observer(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            app = MyApp(
                DATA_PATH,
                tmpdir,
                dry_run=True,
                custom=False,
                autostart=False,
                demo=False,
                enable_tray=False,
            )
            try:
                app._settings.write_setting(1, "background")
                app._settings.write_setting(0, "background-notified")
                sent = []
                app.send_notification = lambda tag, n: sent.append((tag, n.title))  # type: ignore[method-assign]

                app.on_activate()
                app.quit()

                self.assertEqual(sent, [])
                self.assertTrue(app._panels["Presets"]._observer._shutdown.is_set())
            finally:
                app._shutdown()

    def test_closing_window_exits_when_background_mode_is_disabled(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            app = MyApp(
                DATA_PATH,
                tmpdir,
                dry_run=True,
                custom=False,
                autostart=False,
                demo=False,
                enable_tray=False,
            )
            try:
                win = app.on_activate()
                self.assertIsNotNone(win)
                self.assertTrue(app._held.is_set())

                # Toggle the real "Run in the background" switch off, then close
                # the window as the title-bar close button does.
                other = app._panels["Other"]
                background_row = next(
                    row
                    for group in other._groups
                    for row in group._rows
                    if getattr(row, "get_title", lambda: "")() == "Run in the background"
                )
                background_row._switch.setChecked(False)
                self._drain(app)
                self.assertEqual(app._settings.read_setting("background"), 0)
                self.assertFalse(app._held.is_set())

                win.close()
                self._drain(app)
                self.assertTrue(app._quitting)
                self.assertTrue(app._is_shut_down)
            finally:
                app._shutdown()

    def test_closing_window_keeps_running_when_background_mode_is_enabled(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            app = MyApp(
                DATA_PATH,
                tmpdir,
                dry_run=True,
                custom=False,
                autostart=False,
                demo=False,
                enable_tray=False,
            )
            try:
                app._settings.write_setting(1, "background")
                app._settings.write_setting(1, "background-notified")
                win = app.on_activate()
                self.assertIsNotNone(win)
                win.close()
                self._drain(app)
                self.assertFalse(app._is_shut_down)
                self.assertFalse(app._quitting)
            finally:
                app._shutdown()

    @staticmethod
    def _drain(app) -> None:
        for _ in range(10):
            app._qt_app.processEvents()

    def test_preset_save_worker_marshals_list_presets_to_gui_thread(self):
        import time
        from PyQt6.QtWidgets import QApplication

        with tempfile.TemporaryDirectory() as tmpdir:
            app = MyApp(
                DATA_PATH,
                tmpdir,
                dry_run=True,
                custom=False,
                autostart=False,
                demo=False,
                enable_tray=False,
            )
            try:
                presets = app._panels["Presets"]
                presets._name_row.set_text("My Saved Preset")
                # Uncheck all device includes so save finishes immediately without serial hardware
                presets._includes = {}
                presets._save_preset()

                deadline = time.monotonic() + 3.0
                target = Path(tmpdir) / "presets" / "My Saved Preset.yml"
                while time.monotonic() < deadline and not target.is_file():
                    QApplication.processEvents()
                    time.sleep(0.02)

                # Pump queued invoke_main events from worker thread onto GUI thread
                for _ in range(10):
                    QApplication.processEvents()
                    time.sleep(0.01)

                self.assertTrue(target.is_file())
                titles = [
                    r.get_title()
                    for r in presets._presets_list_group._rows
                    if hasattr(r, "get_title")
                ]
                self.assertIn("My Saved Preset", titles)
            finally:
                app._shutdown()

    def test_other_panel_tray_icon_mode_persists_and_refreshes_tray(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            app = MyApp(
                DATA_PATH,
                tmpdir,
                dry_run=True,
                custom=False,
                autostart=False,
                demo=False,
                enable_tray=False,
            )
            try:
                other = app._panels["Other"]
                tray_rows = [
                    r
                    for g in other._groups
                    for r in g._rows
                    if hasattr(r, "get_title") and r.get_title() == "Tray icon"
                ]
                self.assertEqual(len(tray_rows), 1)
                tray_row = tray_rows[0]
                self.assertEqual(tray_row.get_value(), 0)

                fake_tray = mock.MagicMock()
                app._tray = fake_tray
                tray_row._combo.setCurrentIndex(2)  # Monochrome dark
                self.assertEqual(app._settings.read_setting("tray-icon-mode"), "dark")
                fake_tray.setIcon.assert_called_once()

                tray_row._combo.setCurrentIndex(3)  # Full color (app icon)
                self.assertEqual(app._settings.read_setting("tray-icon-mode"), "color")
                self.assertEqual(fake_tray.setIcon.call_count, 2)
            finally:
                app._shutdown()


if __name__ == "__main__":
    unittest.main()
