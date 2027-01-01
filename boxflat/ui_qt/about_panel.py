# Copyright (c) 2026, Serhii Malieiev (qBoxflat)
# Based on Boxflat by Tomasz Pakuła (GPL-3.0-only)
"""Qt6 / KDE Plasma About panel rendered as a standard sidebar tab."""

from __future__ import annotations

from typing import Any, Callable

from PyQt6.QtCore import QUrl
from PyQt6.QtGui import QDesktopServices

from boxflat.ui_qt.branding import (
    APP_LICENSE,
    APP_NAME,
    FORK_ISSUES_URL,
    FORK_RELEASES_URL,
    FORK_REPO_URL,
    FORK_VERSION,
    QT_APP_ID,
    UPSTREAM_AUTHOR,
)
from boxflat.ui_qt.conflicts import get_packaging_edition
from boxflat.ui_qt.i18n import tr_format
from boxflat.ui_qt.settings_panel import SettingsPanel
from boxflat.ui_qt.updates import UpdateCheckResult, UpdateCheckWorker
from boxflat.ui_qt.widgets import (
    BoxflatButtonRow,
    BoxflatPreferencesGroup,
    build_about_hero,
    build_about_links_group,
)


class AboutSettings(SettingsPanel):
    """About section displayed as a regular sidebar tab."""

    def __init__(
        self,
        button_callback: Callable[..., Any],
        version: str = "",
        data_path: str | None = None,
    ) -> None:
        self._version = version
        self._data_path = data_path
        self._updates_row: BoxflatButtonRow | None = None
        self._check_updates_btn: Any = None
        self._download_update_btn: Any = None
        self._update_worker: UpdateCheckWorker | None = None
        self._latest_release_url: str = FORK_RELEASES_URL
        super().__init__("About", button_callback)

    def prepare_ui(self) -> None:
        self.add_preferences_page()
        assert self._current_page is not None

        hero = build_about_hero(
            self._current_page,
            app_name=APP_NAME,
            version=self._version,
            developer=UPSTREAM_AUTHOR,
            license_text=APP_LICENSE,
            comments="Community software for Moza Racing",
            data_path=self._data_path,
        )
        self._current_page.add(hero)

        updates_group = self._build_updates_group()
        self._groups.append(updates_group)
        self._current_group = updates_group
        self._current_page.add(updates_group)

        issue_url = f"{FORK_ISSUES_URL}?template=bug_report.md&title=[{self._version}]"
        feature_url = f"{FORK_REPO_URL}/issues/new?template=feature_request.md"
        links_group = build_about_links_group(
            app_name=APP_NAME,
            website=FORK_REPO_URL,
            issue_url=issue_url,
            extra_links=[("Request a feature", feature_url)],
        )
        self._groups.append(links_group)
        self._current_group = links_group
        self._current_page.add(links_group)

    def _build_updates_group(self) -> BoxflatPreferencesGroup:
        updates_group = BoxflatPreferencesGroup("Updates")
        edition = get_packaging_edition()
        if edition == "snap edition":
            row = BoxflatButtonRow(
                "Check for updates",
                subtitle="Updates are managed by Snap Store (snap refresh qboxflat)",
            )
            row.add_button("Releases", lambda: QDesktopServices.openUrl(QUrl(FORK_RELEASES_URL)))
        elif edition == "flatpak edition":
            row = BoxflatButtonRow(
                "Check for updates",
                subtitle=tr_format(
                    "Updates are managed by Flatpak (flatpak update {app_id})",
                    app_id=QT_APP_ID,
                ),
            )
            row.add_button("Releases", lambda: QDesktopServices.openUrl(QUrl(FORK_RELEASES_URL)))
        else:
            row = BoxflatButtonRow(
                "Check for updates",
                subtitle=tr_format("Current version: v{version}", version=FORK_VERSION),
            )
            self._check_updates_btn = row.add_button("Check", self._start_update_check)
            self._download_update_btn = row.add_button("Download", self._open_release_url)
            self._download_update_btn.setVisible(False)
            self._update_worker = UpdateCheckWorker(current_version=FORK_VERSION, parent=row)
            self._update_worker.finished.connect(self._on_update_check_finished)

        self._updates_row = row
        updates_group.add(row)
        return updates_group

    def _start_update_check(self) -> None:
        if self._update_worker is None or self._update_worker.is_running():
            return
        if self._updates_row is not None:
            self._updates_row.set_subtitle("Checking for updates...")
        if self._check_updates_btn is not None:
            self._check_updates_btn.setEnabled(False)
        if self._download_update_btn is not None:
            self._download_update_btn.setVisible(False)
        self._update_worker.start()

    def _on_update_check_finished(self, result: UpdateCheckResult) -> None:
        if self._check_updates_btn is not None:
            self._check_updates_btn.setEnabled(True)
        if self._updates_row is None:
            return
        if result.error:
            self._updates_row.set_subtitle(
                tr_format("Could not check for updates: {error}", error=result.error)
            )
            return
        if result.update_available:
            self._latest_release_url = result.release_url or FORK_RELEASES_URL
            self._updates_row.set_subtitle(
                tr_format("Update available: v{version}", version=result.latest_version)
            )
            if self._download_update_btn is not None:
                self._download_update_btn.setVisible(True)
            return
        self._updates_row.set_subtitle(
            tr_format("You are using the latest version (v{version})", version=FORK_VERSION)
        )

    def _open_release_url(self) -> None:
        QDesktopServices.openUrl(QUrl(self._latest_release_url or FORK_RELEASES_URL))
