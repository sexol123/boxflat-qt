# Copyright (c) 2026, Serhii Malieiev (qBoxflat)
# Based on Boxflat by Tomasz Pakuła (GPL-3.0-only)
"""Qt6 / KDE Plasma About panel rendered as a standard sidebar tab."""

from __future__ import annotations

from typing import Any, Callable

from boxflat.ui_qt.branding import (
    APP_LICENSE,
    APP_NAME,
    FORK_ISSUES_URL,
    FORK_REPO_URL,
    UPSTREAM_AUTHOR,
)
from boxflat.ui_qt.settings_panel import SettingsPanel
from boxflat.ui_qt.widgets import build_about_hero, build_about_links_group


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
            comments="Moza Racing software suite — Qt6/KDE edition",
            data_path=self._data_path,
        )
        self._current_page.add(hero)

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
