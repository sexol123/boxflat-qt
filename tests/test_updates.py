from __future__ import annotations

import io
import json
import os
import unittest
import urllib.error
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication

from boxflat.ui_qt.about_panel import AboutSettings
from boxflat.ui_qt.branding import FORK_RELEASES_URL, FORK_VERSION
from boxflat.ui_qt.updates import (
    UpdateCheckResult,
    fetch_latest_release,
    is_newer_version,
    normalize_version,
    parse_version,
)


def _ensure_app() -> QApplication:
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


class _DummyResponse:
    def __init__(self, payload: object) -> None:
        self._raw = json.dumps(payload).encode("utf-8")

    def read(self) -> bytes:
        return self._raw

    def __enter__(self) -> _DummyResponse:
        return self

    def __exit__(self, *_args: object) -> None:
        return None


class TestUpdateChecker(unittest.TestCase):
    def test_version_parsing_and_comparison(self) -> None:
        self.assertEqual(normalize_version("v0.3.1"), "0.3.1")
        self.assertEqual(normalize_version("0.3.0-rc.1"), "0.3.0")
        self.assertEqual(parse_version("v1.2.3"), (1, 2, 3))
        self.assertTrue(is_newer_version("v0.3.1", "0.3.0"))
        self.assertTrue(is_newer_version("v1.0", "0.9.9"))
        self.assertFalse(is_newer_version("v0.3.0", "0.3.0"))
        self.assertFalse(is_newer_version("v0.2.9", "0.3.0"))

    def test_fetch_latest_release_detects_newer_version(self) -> None:
        response = _DummyResponse(
            {
                "tag_name": "v99.0.0",
                "html_url": "https://github.com/sexol123/qBoxflat/releases/tag/v99.0.0",
            }
        )
        with mock.patch("boxflat.ui_qt.updates.urllib.request.urlopen", return_value=response):
            result = fetch_latest_release(current_version="0.3.0")
        self.assertEqual(result.error, "")
        self.assertEqual(result.latest_version, "99.0.0")
        self.assertTrue(result.update_available)
        self.assertEqual(
            result.release_url,
            "https://github.com/sexol123/qBoxflat/releases/tag/v99.0.0",
        )

    def test_fetch_latest_release_handles_up_to_date_and_errors(self) -> None:
        up_to_date = _DummyResponse({"tag_name": f"v{FORK_VERSION}"})
        with mock.patch("boxflat.ui_qt.updates.urllib.request.urlopen", return_value=up_to_date):
            result = fetch_latest_release(current_version=FORK_VERSION)
        self.assertEqual(result.error, "")
        self.assertFalse(result.update_available)

        http_err = urllib.error.HTTPError(
            FORK_RELEASES_URL, 404, "Not Found", hdrs=None, fp=io.BytesIO(b"")
        )
        with mock.patch("boxflat.ui_qt.updates.urllib.request.urlopen", side_effect=http_err):
            err_result = fetch_latest_release(current_version=FORK_VERSION)
        self.assertEqual(err_result.error, "HTTP 404")
        self.assertFalse(err_result.update_available)

        with mock.patch(
            "boxflat.ui_qt.updates.urllib.request.urlopen",
            side_effect=urllib.error.URLError("offline"),
        ):
            net_result = fetch_latest_release(current_version=FORK_VERSION)
        self.assertEqual(net_result.error, "offline")
        self.assertFalse(net_result.update_available)


class TestAboutUpdateUI(unittest.TestCase):
    def test_native_about_panel_handles_update_states(self) -> None:
        _ensure_app()
        with mock.patch("boxflat.ui_qt.about_panel.get_packaging_edition", return_value=""):
            panel = AboutSettings(lambda _t: None, version=FORK_VERSION)

        self.assertIsNotNone(panel._updates_row)
        self.assertIsNotNone(panel._check_updates_btn)
        self.assertIsNotNone(panel._download_update_btn)
        self.assertFalse(panel._download_update_btn.isVisible())

        panel._on_update_check_finished(
            UpdateCheckResult(
                current_version=FORK_VERSION,
                latest_version="99.0.0",
                release_url="https://github.com/sexol123/qBoxflat/releases/tag/v99.0.0",
                update_available=True,
            )
        )
        self.assertTrue(panel._download_update_btn.isVisibleTo(panel._updates_row))
        self.assertIn("99.0.0", panel._updates_row._subtitle_label.text())

        panel._on_update_check_finished(
            UpdateCheckResult(
                current_version=FORK_VERSION,
                latest_version=FORK_VERSION,
                update_available=False,
            )
        )
        self.assertIn(FORK_VERSION, panel._updates_row._subtitle_label.text())

        panel._on_update_check_finished(
            UpdateCheckResult(current_version=FORK_VERSION, error="offline")
        )
        self.assertIn("offline", panel._updates_row._subtitle_label.text())

    def test_sandbox_editions_skip_network_worker(self) -> None:
        _ensure_app()
        for edition, expected_hint in (
            ("snap edition", "Snap Store"),
            ("flatpak edition", "Flatpak"),
        ):
            with self.subTest(edition=edition):
                with mock.patch(
                    "boxflat.ui_qt.about_panel.get_packaging_edition",
                    return_value=edition,
                ):
                    panel = AboutSettings(lambda _t: None, version=FORK_VERSION)
                self.assertIsNone(panel._update_worker)
                self.assertIsNotNone(panel._updates_row)
                self.assertIn(expected_hint, panel._updates_row._subtitle_label.text())


if __name__ == "__main__":
    unittest.main()
