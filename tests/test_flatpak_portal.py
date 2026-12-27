"""Tests for the XDG Background portal Flatpak autostart helper."""

from __future__ import annotations

import subprocess
import unittest
from types import SimpleNamespace
from unittest import mock

from boxflat.ui_qt.flatpak_portal import (
    build_background_request_command,
    request_background_autostart,
)


class TestFlatpakPortal(unittest.TestCase):
    def test_build_command_structure_for_enable_and_disable(self) -> None:
        enabled_cmd = build_background_request_command(
            True,
            command=("boxflat-qt", "--autostart"),
            reason="Run Boxflat-Qt on startup",
        )
        self.assertEqual(
            enabled_cmd[:10],
            [
                "gdbus",
                "call",
                "--session",
                "--dest",
                "org.freedesktop.portal.Desktop",
                "--object-path",
                "/org/freedesktop/portal/desktop",
                "--method",
                "org.freedesktop.portal.Background.RequestBackground",
                "",
            ],
        )
        options = enabled_cmd[10]
        self.assertEqual(len(enabled_cmd), 11)
        self.assertIn("'reason': <'Run Boxflat-Qt on startup'>", options)
        self.assertIn("'autostart': <true>", options)
        self.assertIn("'commandline': <['boxflat-qt', '--autostart']>", options)
        self.assertTrue(options.startswith("{") and options.endswith("}"))

        disabled_cmd = build_background_request_command(False)
        self.assertIn("'autostart': <false>", disabled_cmd[-1])
        self.assertEqual(len(disabled_cmd), 11)

    def test_build_command_quotes_apostrophes_and_backslashes(self) -> None:
        cmd = build_background_request_command(
            True,
            command=("boxflat-qt", "it's\\tricky"),
            reason="don't ask",
        )
        options = cmd[10]
        self.assertIn("don\\'t ask", options)
        self.assertIn("it\\'s\\\\tricky", options)

    def test_request_returns_false_when_gdbus_is_missing(self) -> None:
        runner = mock.Mock()
        with mock.patch("boxflat.ui_qt.flatpak_portal.shutil.which", return_value=None):
            self.assertFalse(request_background_autostart(True, runner=runner))
        runner.assert_not_called()

    def test_request_invokes_gdbus_without_shell(self) -> None:
        runner = mock.Mock(return_value=SimpleNamespace(returncode=0))
        with mock.patch(
            "boxflat.ui_qt.flatpak_portal.shutil.which", return_value="/usr/bin/gdbus"
        ):
            self.assertTrue(request_background_autostart(False, runner=runner))

        runner.assert_called_once()
        args, kwargs = runner.call_args
        command = args[0]
        self.assertEqual(command[0], "gdbus")
        self.assertIn("org.freedesktop.portal.Background.RequestBackground", command)
        self.assertTrue(kwargs["capture_output"])
        self.assertTrue(kwargs["text"])
        self.assertEqual(kwargs["timeout"], 10)
        self.assertFalse(kwargs["check"])
        self.assertNotIn("shell", kwargs)

    def test_request_handles_portal_failure_and_timeouts(self) -> None:
        with mock.patch(
            "boxflat.ui_qt.flatpak_portal.shutil.which", return_value="/usr/bin/gdbus"
        ):
            failed = mock.Mock(return_value=SimpleNamespace(returncode=1))
            self.assertFalse(request_background_autostart(True, runner=failed))

            for exc in (
                OSError("cannot spawn"),
                subprocess.TimeoutExpired(cmd=["gdbus"], timeout=10),
            ):
                failing = mock.Mock(side_effect=exc)
                self.assertFalse(request_background_autostart(True, runner=failing))


if __name__ == "__main__":
    unittest.main()
