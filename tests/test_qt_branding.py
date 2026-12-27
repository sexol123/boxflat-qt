"""Tests for Boxflat-Qt fork identity, versions, and shared paths."""

from __future__ import annotations

import unittest

from boxflat.ui_qt import branding


class TestQtBranding(unittest.TestCase):
    def test_fork_identity_and_version_constants(self) -> None:
        self.assertEqual(branding.APP_NAME, "Boxflat-Qt")
        self.assertEqual(branding.QT_APP_ID, "io.github.sexol123.boxflat-qt")
        self.assertEqual(branding.UPSTREAM_APP_ID, "io.github.lawstorant.boxflat")
        self.assertEqual(branding.FORK_VERSION, "0.2.0")
        self.assertEqual(branding.QT_PORT_VERSION, branding.FORK_VERSION)
        self.assertEqual(branding.APP_LICENSE, "GPL-3.0-only")

    def test_format_version_label_combines_fork_and_upstream_versions(self) -> None:
        self.assertEqual(branding.format_version_label("v1.37.2"), "v0.2.0 · upstream v1.37.2")
        self.assertEqual(
            branding.format_version_label("v1.37.2-flatpak"),
            "v0.2.0 · upstream v1.37.2",
        )
        self.assertEqual(
            branding.format_version_label("  v1.37.2  "),
            "v0.2.0 · upstream v1.37.2",
        )
        self.assertEqual(branding.format_version_label(""), "v0.2.0")
        self.assertEqual(branding.format_version_label("   "), "v0.2.0")

    def test_install_paths_use_namespaced_qt_directories(self) -> None:
        self.assertEqual(branding.NATIVE_INSTALL_DIR, "/usr/share/boxflat-qt")
        self.assertEqual(branding.NATIVE_DATA_PATH, "/usr/share/boxflat-qt/data")
        self.assertEqual(branding.FLATPAK_INSTALL_DIR, "/app/share/boxflat-qt")
        self.assertEqual(branding.FLATPAK_DATA_PATH, "/app/share/boxflat-qt/data")

    def test_project_urls_are_https_and_use_fork_repository(self) -> None:
        self.assertEqual(branding.FORK_REPO_URL, "https://github.com/sexol123/boxflat-qt")
        self.assertEqual(branding.FORK_ISSUES_URL, f"{branding.FORK_REPO_URL}/issues/new")
        self.assertTrue(branding.UDEV_GUIDE_URL.startswith(branding.FORK_REPO_URL))
        self.assertTrue(branding.UDEV_GUIDE_URL.endswith("#flatpak-udev-rule"))
        for url in (
            branding.FORK_REPO_URL,
            branding.FORK_ISSUES_URL,
            branding.UPSTREAM_URL,
            branding.UDEV_GUIDE_URL,
            branding.FFB_DRIVER_URL,
        ):
            self.assertTrue(url.startswith("https://"), url)


if __name__ == "__main__":
    unittest.main()
