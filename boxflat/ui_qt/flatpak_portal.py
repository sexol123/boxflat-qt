# Copyright (c) 2026, Serhii Malieiev (Boxflat-Qt)
"""Minimal XDG Desktop Portal helpers for Boxflat-Qt inside Flatpak.

The Qt frontend cannot use the GTK-only ``Xdp`` bindings, so Flatpak autostart
is requested through the standard ``org.freedesktop.portal.Background``
interface via ``gdbus`` when available.
"""

from __future__ import annotations

import shutil
import subprocess
from collections.abc import Callable, Sequence
from typing import Any


def _quote_gvariant_string(value: str) -> str:
    return value.replace("\\", "\\\\").replace("'", "\\'")


def build_background_request_command(
    enabled: bool,
    command: Sequence[str] = ("boxflat-qt", "--autostart"),
    reason: str = "Run Boxflat-Qt on startup",
) -> list[str]:
    """Build the ``gdbus`` command requesting XDG portal background autostart."""
    quoted_command = ", ".join(f"'{_quote_gvariant_string(part)}'" for part in command)
    options = (
        "{"
        f"'reason': <'{_quote_gvariant_string(reason)}'>, "
        f"'autostart': <{'true' if enabled else 'false'}>, "
        f"'commandline': <[{quoted_command}]>"
        "}"
    )
    return [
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
        options,
    ]


def request_background_autostart(
    enabled: bool,
    command: Sequence[str] = ("boxflat-qt", "--autostart"),
    reason: str = "Run Boxflat-Qt on startup",
    runner: Callable[..., Any] | None = None,
) -> bool:
    """Ask the host portal to enable/disable Flatpak autostart.

    Returns True when the portal call succeeded. Missing ``gdbus``, portal
    errors, and timeouts are reported as False so the UI never crashes.
    """
    if shutil.which("gdbus") is None:
        return False

    run = runner or subprocess.run
    try:
        proc = run(
            build_background_request_command(enabled, command=command, reason=reason),
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return getattr(proc, "returncode", 1) == 0
