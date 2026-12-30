"""Tests for Flatpak udev/device-access checks and host command helpers."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from boxflat.ui_qt.conflicts import is_snap_environment
from boxflat.ui_qt.udev import (
    HOST_UDEV_RULES_PATH,
    build_flatpak_udev_command,
    build_snap_udev_command,
    connected_moza_tty_devices,
    find_disconnected_snap_plugs,
    find_inaccessible_device_paths,
    load_bundled_udev_rules,
)


class TestQtUdev(unittest.TestCase):
    def test_connected_moza_tty_devices_filters_by_sysfs_vendor(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            dev_dir = root / "dev"
            sysfs_dir = root / "sys"
            dev_dir.mkdir()
            (dev_dir / "ttyACM0").write_text("", encoding="utf-8")
            (dev_dir / "ttyACM1").write_text("", encoding="utf-8")
            (dev_dir / "ttyACM2").write_text("", encoding="utf-8")

            # ttyACM0 -> Moza (346e)
            (sysfs_dir / "ttyACM0" / "device").mkdir(parents=True)
            (sysfs_dir / "ttyACM0" / "device" / "idVendor").write_text("346e\n", encoding="utf-8")
            # ttyACM1 -> non-Moza (1234)
            (sysfs_dir / "ttyACM1" / "device").mkdir(parents=True)
            (sysfs_dir / "ttyACM1" / "device" / "idVendor").write_text("1234\n", encoding="utf-8")
            # ttyACM2 -> no sysfs metadata (treated as potential Moza device)

            devices = connected_moza_tty_devices(
                dev_glob=str(dev_dir / "ttyACM*"),
                sysfs_root=sysfs_dir,
            )
            self.assertEqual(
                devices,
                [str(dev_dir / "ttyACM0"), str(dev_dir / "ttyACM2")],
            )

    def test_find_inaccessible_device_paths_checks_uinput_and_connected_ttys(self) -> None:
        missing = find_inaccessible_device_paths(
            uinput_path="/dev/uinput",
            tty_devices=["/dev/ttyACM0", "/dev/ttyACM1"],
            checker=lambda path: path == "/dev/ttyACM0",
        )
        self.assertEqual(missing, ["/dev/uinput", "/dev/ttyACM1"])

        all_ok = find_inaccessible_device_paths(
            uinput_path="/dev/uinput",
            tty_devices=["/dev/ttyACM0"],
            checker=lambda _path: True,
        )
        self.assertEqual(all_ok, [])

    def test_build_flatpak_udev_command_targets_host_rules_without_pkexec(self) -> None:
        cmd = build_flatpak_udev_command('SUBSYSTEM=="misc", KERNEL=="uinput"')
        self.assertIn(HOST_UDEV_RULES_PATH, cmd)
        self.assertIn("udevadm control --reload-rules", cmd)
        self.assertIn("udevadm trigger", cmd)
        self.assertNotIn("pkexec", cmd)

    def test_load_bundled_udev_rules_reads_repo_rules(self) -> None:
        repo_data = Path(__file__).resolve().parents[1] / "data"
        rules = load_bundled_udev_rules(repo_data)
        self.assertIn("346e", rules)
        self.assertIn("uinput", rules)

    def test_flatpak_udev_warning_shows_copy_button_and_skips_pkexec(self) -> None:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PyQt6.QtWidgets import QApplication, QMessageBox
        from boxflat.ui_qt.app import MyApp

        data_path = str(Path(__file__).resolve().parents[1] / "data")
        with tempfile.TemporaryDirectory() as tmpdir:
            app = MyApp(
                data_path,
                tmpdir,
                dry_run=True,
                custom=False,
                autostart=False,
                demo=False,
                enable_tray=False,
            )
            try:
                win = app.on_activate()
                copy_btn = object()
                close_btn = object()
                fake_box = mock.MagicMock()
                fake_box.addButton.side_effect = [copy_btn, close_btn]
                fake_box.clickedButton.return_value = copy_btn
                qmsgbox_cls = mock.MagicMock(return_value=fake_box)
                qmsgbox_cls.Icon = QMessageBox.Icon
                qmsgbox_cls.ButtonRole = QMessageBox.ButtonRole

                with (
                    mock.patch("boxflat.ui_qt.app.is_flatpak_environment", return_value=True),
                    mock.patch(
                        "boxflat.ui_qt.app.find_inaccessible_device_paths",
                        return_value=["/dev/uinput", "/dev/ttyACM0"],
                    ),
                    mock.patch("boxflat.ui_qt.app.QMessageBox", qmsgbox_cls),
                ):
                    win.check_udev(data_path)

                fake_box.addButton.assert_any_call("Copy", QMessageBox.ButtonRole.ActionRole)
                fake_box.addButton.assert_any_call("Close", QMessageBox.ButtonRole.RejectRole)
                self.assertIn("/dev/uinput", fake_box.setInformativeText.call_args[0][0])
                self.assertIn("/dev/ttyACM0", fake_box.setInformativeText.call_args[0][0])
                self.assertNotIn("pkexec", QApplication.clipboard().text())
                self.assertIn("udevadm control --reload-rules", QApplication.clipboard().text())
            finally:
                app._shutdown()

    def test_is_snap_environment_detects_snap_vars(self) -> None:
        self.assertFalse(is_snap_environment({}))
        self.assertTrue(is_snap_environment({"SNAP": "/snap/qboxflat/1"}))
        self.assertTrue(is_snap_environment({"SNAP_NAME": "qboxflat"}))

    def test_find_inaccessible_device_paths_can_skip_uinput(self) -> None:
        missing = find_inaccessible_device_paths(
            uinput_path="/dev/uinput",
            include_uinput=False,
            tty_devices=["/dev/ttyACM0"],
            checker=lambda _path: True,
        )
        self.assertEqual(missing, [])

    def test_find_disconnected_snap_plugs_checks_snapctl(self) -> None:
        self.assertEqual(
            find_disconnected_snap_plugs(which=lambda _name: None),
            [],
        )

        def _fake_runner(cmd: list[str], **_kwargs: object) -> mock.MagicMock:
            proc = mock.MagicMock()
            proc.returncode = 0 if cmd[-1] == "hardware-observe" else 1
            return proc

        self.assertEqual(
            find_disconnected_snap_plugs(
                plugs=("raw-usb", "hardware-observe", "joystick"),
                which=lambda _name: "/usr/bin/snapctl",
                runner=_fake_runner,
            ),
            ["raw-usb", "joystick"],
        )

    def test_build_snap_udev_command_includes_plugs_and_udev_rules(self) -> None:
        cmd = build_snap_udev_command(
            '# comment to strip\n\nSUBSYSTEM=="tty", KERNEL=="ttyACM*"',
            snap_name="qboxflat",
        )
        self.assertIn("sudo snap connect qboxflat:raw-usb", cmd)
        self.assertIn("sudo snap connect qboxflat:hardware-observe", cmd)
        self.assertIn("sudo snap connect qboxflat:joystick", cmd)
        self.assertIn(HOST_UDEV_RULES_PATH, cmd)
        self.assertIn("udevadm control --reload-rules", cmd)
        self.assertNotIn("# comment to strip", cmd)
        self.assertNotIn("pkexec", cmd)

    def test_snap_udev_warning_shows_copy_and_guide_buttons(self) -> None:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PyQt6.QtWidgets import QApplication, QDialog, QPlainTextEdit, QPushButton
        from boxflat.ui_qt.app import MyApp

        data_path = str(Path(__file__).resolve().parents[1] / "data")
        with tempfile.TemporaryDirectory() as tmpdir:
            app = MyApp(
                data_path,
                tmpdir,
                dry_run=True,
                custom=False,
                autostart=False,
                demo=False,
                enable_tray=False,
            )
            try:
                win = app.on_activate()
                captured_dialogs: list[QDialog] = []
                real_build = win._build_snap_access_dialog

                def _capture_and_exercise(
                    missing_paths: list[str],
                    command: str,
                    disconnected_plugs: list[str] | None = None,
                ) -> QDialog:
                    dlg = real_build(missing_paths, command, disconnected_plugs)
                    captured_dialogs.append(dlg)
                    return dlg

                with (
                    mock.patch("boxflat.ui_qt.app.is_flatpak_environment", return_value=False),
                    mock.patch("boxflat.ui_qt.app.is_snap_environment", return_value=True),
                    mock.patch(
                        "boxflat.ui_qt.app.find_inaccessible_device_paths",
                        return_value=["/dev/ttyACM0"],
                    ),
                    mock.patch(
                        "boxflat.ui_qt.app.find_disconnected_snap_plugs",
                        return_value=["raw-usb", "hardware-observe", "joystick"],
                    ),
                    mock.patch("boxflat.ui_qt.app.QDesktopServices.openUrl") as open_url,
                    mock.patch.object(win, "_build_snap_access_dialog", side_effect=_capture_and_exercise),
                    mock.patch.object(QDialog, "exec", return_value=int(QDialog.DialogCode.Accepted)),
                ):
                    win.check_udev(data_path)

                self.assertEqual(len(captured_dialogs), 1)
                dlg = captured_dialogs[0]
                cmd_field = dlg.findChild(QPlainTextEdit, "snapCommandField")
                copy_btn = dlg.findChild(QPushButton, "snapCopyButton")
                guide_btn = dlg.findChild(QPushButton, "snapGuideButton")
                close_btn = dlg.findChild(QPushButton, "snapCloseButton")
                self.assertIsNotNone(cmd_field)
                self.assertIsNotNone(copy_btn)
                self.assertIsNotNone(guide_btn)
                self.assertIsNotNone(close_btn)

                with mock.patch("boxflat.ui_qt.app.QDesktopServices.openUrl") as open_url:
                    guide_btn.click()
                    open_url.assert_called_once()
                    self.assertEqual(dlg.result(), 0)

                copy_btn.click()
                self.assertEqual(copy_btn.text(), "Copy")
                self.assertEqual(dlg.result(), 0)
                self.assertIn("/dev/ttyACM0", win._build_snap_access_message(["/dev/ttyACM0"]))
                self.assertIn("sudo snap connect", QApplication.clipboard().text())
                self.assertIn("udevadm control --reload-rules", QApplication.clipboard().text())
                self.assertEqual(cmd_field.toPlainText(), QApplication.clipboard().text())
                self.assertIsNone(win._settings.read_setting("rules-version"))
            finally:
                app._shutdown()

    def test_snap_udev_first_run_notice_without_connected_devices_runs_once(self) -> None:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PyQt6.QtWidgets import QDialog
        from boxflat.ui_qt.app import MyApp

        data_path = str(Path(__file__).resolve().parents[1] / "data")
        with tempfile.TemporaryDirectory() as tmpdir:
            app = MyApp(
                data_path,
                tmpdir,
                dry_run=True,
                custom=False,
                autostart=False,
                demo=False,
                enable_tray=False,
            )
            try:
                win = app.on_activate()
                with (
                    mock.patch("boxflat.ui_qt.app.is_flatpak_environment", return_value=False),
                    mock.patch("boxflat.ui_qt.app.is_snap_environment", return_value=True),
                    mock.patch("boxflat.ui_qt.app.find_inaccessible_device_paths", return_value=[]),
                    mock.patch("boxflat.ui_qt.app.find_disconnected_snap_plugs", return_value=[]),
                    mock.patch("boxflat.ui_qt.app.connected_moza_tty_devices", return_value=[]),
                    mock.patch.object(QDialog, "exec", return_value=int(QDialog.DialogCode.Accepted)) as exec_mock,
                ):
                    win.check_udev(data_path)
                    win.check_udev(data_path)

                self.assertEqual(exec_mock.call_count, 1)
                self.assertEqual(win._settings.read_setting("rules-version"), 2)
            finally:
                app._shutdown()

    def test_snap_udev_keeps_warning_while_plugs_disconnected(self) -> None:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PyQt6.QtWidgets import QDialog
        from boxflat.ui_qt.app import MyApp

        data_path = str(Path(__file__).resolve().parents[1] / "data")
        with tempfile.TemporaryDirectory() as tmpdir:
            app = MyApp(
                data_path,
                tmpdir,
                dry_run=True,
                custom=False,
                autostart=False,
                demo=False,
                enable_tray=False,
            )
            try:
                win = app.on_activate()
                with (
                    mock.patch("boxflat.ui_qt.app.is_flatpak_environment", return_value=False),
                    mock.patch("boxflat.ui_qt.app.is_snap_environment", return_value=True),
                    mock.patch("boxflat.ui_qt.app.find_inaccessible_device_paths", return_value=[]),
                    mock.patch(
                        "boxflat.ui_qt.app.find_disconnected_snap_plugs",
                        return_value=["raw-usb", "joystick"],
                    ),
                    mock.patch.object(QDialog, "exec", return_value=int(QDialog.DialogCode.Accepted)) as exec_mock,
                ):
                    win.check_udev(data_path)
                    win.check_udev(data_path)

                self.assertEqual(exec_mock.call_count, 2)
                self.assertIsNone(win._settings.read_setting("rules-version"))
            finally:
                app._shutdown()

    def test_build_snap_udev_command_targets_only_missing_items(self) -> None:
        only_one_plug = build_snap_udev_command(
            plugs=["hardware-observe"],
            include_udev=False,
        )
        self.assertEqual(only_one_plug, "sudo snap connect qboxflat:hardware-observe")

        only_udev = build_snap_udev_command(
            'SUBSYSTEM=="tty", KERNEL=="ttyACM*"',
            plugs=[],
            include_udev=True,
        )
        self.assertNotIn("snap connect", only_udev)
        self.assertIn("udevadm control --reload-rules", only_udev)

    def test_serial_handler_falls_back_to_threads_when_semlock_blocked(self) -> None:
        from boxflat.serial_handler import SerialHandler

        with (
            mock.patch("boxflat.serial_handler.Queue", side_effect=PermissionError("SemLock blocked")),
            mock.patch("boxflat.serial_handler.Serial", side_effect=OSError("no device")),
        ):
            handler = SerialHandler("/dev/null", 0x7E, "base")
            handler.write_bytes(b"\x7e\x02")
            handler.stop()

    def test_serial_handler_cancels_mp_queue_join_threads_on_native_and_flatpak(self) -> None:
        from boxflat.serial_handler import SerialHandler

        fake_queues = [mock.MagicMock(), mock.MagicMock(), mock.MagicMock()]
        with (
            mock.patch("boxflat.serial_handler.Queue", side_effect=fake_queues),
            mock.patch("boxflat.serial_handler.Event", return_value=mock.MagicMock()),
            mock.patch("boxflat.serial_handler.Process", return_value=mock.MagicMock()),
        ):
            handler = SerialHandler("/dev/null", 0x7E, "base")
            handler.stop()

        for q in fake_queues:
            q.cancel_join_thread.assert_called_once()

    def test_sidebar_shows_packaging_badge_only_in_snap_or_flatpak(self) -> None:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PyQt6.QtWidgets import QLabel
        from boxflat.ui_qt.app import MyApp

        data_path = str(Path(__file__).resolve().parents[1] / "data")
        for env_patch, expected in (
            ({"SNAP": "/snap/qboxflat/1", "FLATPAK_ID": "", "BOXFLAT_FLATPAK_EDITION": ""}, "snap edition"),
            ({"SNAP": "", "SNAP_NAME": "", "FLATPAK_ID": "io.github.sexol123.qBoxflat"}, "flatpak edition"),
            ({"SNAP": "", "SNAP_NAME": "", "FLATPAK_ID": "", "BOXFLAT_FLATPAK_EDITION": ""}, None),
        ):
            with tempfile.TemporaryDirectory() as tmpdir:
                with mock.patch.dict(os.environ, env_patch, clear=False):
                    app = MyApp(
                        data_path,
                        tmpdir,
                        dry_run=True,
                        custom=False,
                        autostart=False,
                        demo=False,
                        enable_tray=False,
                    )
                    try:
                        win = app.on_activate()
                        badges = [
                            lbl.text()
                            for lbl in win.findChildren(QLabel)
                            if lbl.property("boxflatPackagingBadge") is True
                        ]
                        expected_badges = [expected, expected] if expected else []
                        self.assertEqual(badges, expected_badges)
                    finally:
                        app._shutdown()


if __name__ == "__main__":
    unittest.main()
