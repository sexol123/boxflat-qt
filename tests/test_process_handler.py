"""Tests for boxflat.process_handler, including Flatpak flatpak-spawn error handling."""

from __future__ import annotations

import subprocess
import unittest
from unittest import mock

import psutil

from boxflat import process_handler


class TestProcessHandler(unittest.TestCase):
    def test_ps_flatpak_parses_spawned_output(self) -> None:
        fake_proc = mock.MagicMock()
        fake_proc.username.return_value = "serhii"
        with (
            mock.patch.object(process_handler.psutil, "Process", return_value=fake_proc),
            mock.patch.object(
                process_handler.subprocess,
                "check_output",
                return_value=b"acc.exe /games/acc.exe\npython3 /usr/bin/qboxflat\n",
            ) as check_output,
        ):
            tokens = process_handler._ps_flatpak()

        self.assertEqual(tokens, ["acc.exe", "/games/acc.exe", "python3", "/usr/bin/qboxflat"])
        cmd = check_output.call_args[0][0]
        self.assertEqual(cmd[:3], ["flatpak-spawn", "--host", "ps"])

    def test_ps_flatpak_catches_subprocess_oserror_and_psutil_errors(self) -> None:
        fake_proc = mock.MagicMock()
        fake_proc.username.return_value = "serhii"

        for exc in (
            FileNotFoundError("flatpak-spawn not found"),
            subprocess.TimeoutExpired(cmd=["flatpak-spawn"], timeout=5),
            subprocess.CalledProcessError(returncode=1, cmd=["flatpak-spawn"]),
        ):
            with (
                mock.patch.object(process_handler.psutil, "Process", return_value=fake_proc),
                mock.patch.object(process_handler.subprocess, "check_output", side_effect=exc),
            ):
                self.assertEqual(process_handler._ps_flatpak(), [])

        with mock.patch.object(
            process_handler.psutil,
            "Process",
            side_effect=psutil.AccessDenied(pid=1),
        ):
            self.assertEqual(process_handler._ps_flatpak(), [])

    def test_list_processes_filters_and_deduplicates_flatpak_entries(self) -> None:
        with (
            mock.patch.object(process_handler, "FLATPAK", True),
            mock.patch.object(
                process_handler,
                "_ps_flatpak",
                return_value=["-v", "/games/ets2.exe", "/other/ets2.exe", "steam"],
            ),
        ):
            self.assertEqual(process_handler.list_processes("ets2"), ["ets2.exe"])


if __name__ == "__main__":
    unittest.main()
