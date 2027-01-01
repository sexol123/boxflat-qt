# Copyright (c) 2026, Serhii Malieiev (qBoxflat)
# Based on Boxflat by Tomasz Pakuła (GPL-3.0-only)
"""Manual update check helper for native qBoxflat builds."""

from __future__ import annotations

import json
import re
import threading
import urllib.error
import urllib.request
from dataclasses import dataclass

from PyQt6.QtCore import QObject, pyqtSignal

from boxflat.ui_qt.branding import (
    APP_NAME,
    FORK_RELEASES_API_URL,
    FORK_RELEASES_URL,
    FORK_VERSION,
)

_VERSION_RE = re.compile(r"^v?(\d+(?:\.\d+)*)")


@dataclass(frozen=True)
class UpdateCheckResult:
    """Outcome of a single manual GitHub Releases update check."""

    current_version: str
    latest_version: str = ""
    release_url: str = ""
    update_available: bool = False
    error: str = ""


def normalize_version(version_str: str) -> str:
    """Strip leading 'v' and prerelease suffixes into a clean numeric version."""
    text = (version_str or "").strip()
    match = _VERSION_RE.match(text)
    if not match:
        return ""
    return match.group(1)


def parse_version(version_str: str) -> tuple[int, ...]:
    """Parse a version string like 'v0.3.1' into a comparable integer tuple."""
    normalized = normalize_version(version_str)
    if not normalized:
        return (0,)
    return tuple(int(part) for part in normalized.split("."))


def is_newer_version(latest: str, current: str) -> bool:
    """Return True when *latest* is strictly newer than *current*."""
    latest_parts = parse_version(latest)
    current_parts = parse_version(current)
    width = max(len(latest_parts), len(current_parts))
    padded_latest = latest_parts + (0,) * (width - len(latest_parts))
    padded_current = current_parts + (0,) * (width - len(current_parts))
    return padded_latest > padded_current


def fetch_latest_release(
    current_version: str = FORK_VERSION,
    api_url: str = FORK_RELEASES_API_URL,
    timeout: float = 6.0,
) -> UpdateCheckResult:
    """Fetch the latest GitHub release metadata synchronously."""
    request = urllib.request.Request(
        api_url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"{APP_NAME}/{current_version}",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return UpdateCheckResult(
            current_version=current_version,
            error=f"HTTP {exc.code}",
        )
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        reason = getattr(exc, "reason", None) or str(exc)
        return UpdateCheckResult(
            current_version=current_version,
            error=str(reason),
        )
    except (json.JSONDecodeError, UnicodeDecodeError, ValueError) as exc:
        return UpdateCheckResult(
            current_version=current_version,
            error=str(exc),
        )

    if not isinstance(payload, dict):
        return UpdateCheckResult(
            current_version=current_version,
            error="Invalid release response",
        )

    raw_tag = str(payload.get("tag_name") or payload.get("name") or "").strip()
    latest = normalize_version(raw_tag)
    if not latest:
        return UpdateCheckResult(
            current_version=current_version,
            error="Missing release version",
        )

    release_url = str(payload.get("html_url") or FORK_RELEASES_URL).strip()
    return UpdateCheckResult(
        current_version=current_version,
        latest_version=latest,
        release_url=release_url,
        update_available=is_newer_version(latest, current_version),
    )


class UpdateCheckWorker(QObject):
    """Background worker that emits ``finished(UpdateCheckResult)`` on the Qt thread."""

    finished = pyqtSignal(object)

    def __init__(
        self,
        current_version: str = FORK_VERSION,
        api_url: str = FORK_RELEASES_API_URL,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._current_version = current_version
        self._api_url = api_url
        self._running = False

    def is_running(self) -> bool:
        return self._running

    def start(self) -> None:
        if self._running:
            return
        self._running = True
        thread = threading.Thread(target=self._run, daemon=True)
        thread.start()

    def _run(self) -> None:
        try:
            result = fetch_latest_release(
                current_version=self._current_version,
                api_url=self._api_url,
            )
        finally:
            self._running = False
        self.finished.emit(result)
