# Copyright (c) 2026, Serhii Malieiev (qBoxflat)
"""Single source of truth for qBoxflat fork metadata, attribution, and links."""

APP_NAME = "qBoxflat"
QT_APP_ID = "io.github.sexol123.qBoxflat"
UPSTREAM_APP_ID = "io.github.lawstorant.boxflat"
LEGACY_QT_APP_ID = "io.github.sexol123.boxflat-qt"
FORK_VERSION = "0.3.1"
# Backwards-compatible alias used by older integrations.
QT_PORT_VERSION = FORK_VERSION
APP_LICENSE = "GPL-3.0-only"

FORK_AUTHOR = "Serhii Malieiev"
FORK_COPYRIGHT = "© 2026 Serhii Malieiev (qBoxflat)"
FORK_REPO_URL = "https://github.com/sexol123/qBoxflat"
FORK_RELEASES_URL = f"{FORK_REPO_URL}/releases/latest"
FORK_RELEASES_API_URL = "https://api.github.com/repos/sexol123/qBoxflat/releases/latest"
FORK_ISSUES_URL = f"{FORK_REPO_URL}/issues/new"

UPSTREAM_NAME = "Boxflat"
UPSTREAM_AUTHOR = "Tomasz Pakuła"
UPSTREAM_COPYRIGHT = "© 2025 Tomasz Pakuła (Using Arch BTW)"
UPSTREAM_URL = "https://github.com/Lawstorant/boxflat"
UDEV_GUIDE_URL = f"{FORK_REPO_URL}?tab=readme-ov-file#flatpak-udev-rule"
FFB_DRIVER_URL = "https://github.com/JacKeTUs/universal-pidff"

NATIVE_INSTALL_DIR = "/usr/share/qboxflat"
NATIVE_DATA_PATH = f"{NATIVE_INSTALL_DIR}/data"
FLATPAK_INSTALL_DIR = "/app/share/qboxflat"
FLATPAK_DATA_PATH = f"{FLATPAK_INSTALL_DIR}/data"


def format_version_label(upstream_version: str) -> str:
    """Format combined fork + upstream core version label."""
    base = (upstream_version or "").strip().removesuffix("-flatpak")
    if base:
        return f"v{FORK_VERSION} · upstream {base}"
    return f"v{FORK_VERSION}"
