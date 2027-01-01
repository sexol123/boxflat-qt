#!/usr/bin/env python3
"""Ownership policy for files shared between upstream Boxflat and qBoxflat.

Every path that differs from the recorded upstream baseline must be classified
here. Unclassified upstream files are upstream-owned and must not be modified
by the fork. This keeps `git merge upstream/main` predictable and makes every
fork customization explicit, documented, and covered by tests.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASELINE_RELATIVE_PATH = "tools/upstream_baseline.json"

UPSTREAM_REMOTE = "upstream"
UPSTREAM_URL = "https://github.com/Lawstorant/boxflat.git"
UPSTREAM_BRANCH = "main"
UPSTREAM_REF = f"{UPSTREAM_REMOTE}/{UPSTREAM_BRANCH}"

CATEGORY_FORK_OWNED = "fork-owned"
CATEGORY_INTEGRATION_SEAM = "integration-seam"
CATEGORY_SHARED_PATCH = "shared-patch"
CATEGORY_FORK_REPLACED = "fork-replaced"

CATEGORIES = (
    CATEGORY_FORK_OWNED,
    CATEGORY_INTEGRATION_SEAM,
    CATEGORY_SHARED_PATCH,
    CATEGORY_FORK_REPLACED,
)

CATEGORY_LABELS = {
    CATEGORY_FORK_OWNED: "Fork-owned (new fork file or directory)",
    CATEGORY_INTEGRATION_SEAM: "Integration seam (fork block inside an upstream file)",
    CATEGORY_SHARED_PATCH: "Shared patch (intentional functional customization)",
    CATEGORY_FORK_REPLACED: "Fork-replaced upstream file (keep fork version, port manually)",
}

# Only these categories must point at at least one executable regression test.
CATEGORIES_REQUIRING_TESTS = {
    CATEGORY_INTEGRATION_SEAM,
    CATEGORY_SHARED_PATCH,
    CATEGORY_FORK_REPLACED,
}


@dataclass(frozen=True)
class PolicyEntry:
    path: str
    category: str
    reason: str
    tests: tuple[str, ...] = ()

    @property
    def is_prefix(self) -> bool:
        return self.path.endswith("/")


# Paths are repository-relative POSIX paths. Entries ending with "/" are
# directory prefixes; exact paths always take precedence over prefixes.
FILE_POLICY: tuple[PolicyEntry, ...] = (
    # ------------------------------------------------------------------
    # Fork-controlled UI, packaging, metadata, tooling and tests
    # ------------------------------------------------------------------
    PolicyEntry(
        "README.md",
        CATEGORY_FORK_REPLACED,
        "README is fork-specific; keep ours on upstream conflicts and port only relevant upstream usage notes manually.",
        ("tests/test_project_consistency.py",),
    ),
    PolicyEntry(
        "install.sh",
        CATEGORY_FORK_REPLACED,
        "Fork installer is Qt-only (native/Flatpak staging, legacy migration, udev handling); port upstream installer fixes manually.",
        ("tests/test_qt_app.py", "tests/test_project_consistency.py"),
    ),
    PolicyEntry(
        "quick-install.sh",
        CATEGORY_FORK_OWNED,
        "One-line native installer for supported distributions; downloads the latest main source, installs dependencies, and launches qBoxflat.",
        ("tests/test_project_consistency.py",),
    ),
    PolicyEntry(
        "README-QT.md",
        CATEGORY_FORK_OWNED,
        "Fork development, packaging, release and upstream-sync guide.",
        ("tests/test_project_consistency.py",),
    ),
    PolicyEntry(
        "AGENTS.md",
        CATEGORY_FORK_OWNED,
        "Fork agent rules.",
    ),
    PolicyEntry(
        "CONTRIBUTING.md",
        CATEGORY_FORK_OWNED,
        "Fork contributor guide (Git Flow, upstream policy, verification gate, translations, and presets).",
    ),
    PolicyEntry(
        ".agents/",
        CATEGORY_FORK_OWNED,
        "Fork project skills and workflow guidance.",
    ),
    PolicyEntry(
        "qboxflat.sh",
        CATEGORY_FORK_OWNED,
        "qBoxflat Qt/Flatpak launcher wrapper; upstream boxflat.sh remains source-only.",
        ("tests/test_qt_app.py", "tests/test_project_consistency.py"),
    ),
    PolicyEntry(
        "requirements-qt.txt",
        CATEGORY_FORK_OWNED,
        "Fork Qt/KDE dependency list.",
    ),
    PolicyEntry(
        "io.github.sexol123.qBoxflat.desktop",
        CATEGORY_FORK_OWNED,
        "Fork desktop entry.",
        ("tests/test_project_consistency.py",),
    ),
    PolicyEntry(
        "io.github.sexol123.qBoxflat.metainfo.xml",
        CATEGORY_FORK_OWNED,
        "Fork AppStream metadata.",
        ("tests/test_project_consistency.py",),
    ),
    PolicyEntry(
        "data/autostart-qboxflat.desktop",
        CATEGORY_FORK_OWNED,
        "qBoxflat XDG autostart template.",
        ("tests/test_qt_app.py", "tests/test_project_consistency.py"),
    ),
    PolicyEntry(
        "data/presets/",
        CATEGORY_FORK_OWNED,
        "Bundled presets shipped by the fork (including converted Moza R3 / SR-P Lite presets).",
        ("tests/test_presets_io.py", "tests/test_pithouse_presets.py", "tests/test_project_consistency.py"),
    ),
    PolicyEntry(
        "tools/convert_pithouse_presets.py",
        CATEGORY_FORK_OWNED,
        "MOZA Pit House (.mzpreset) to Boxflat YAML preset converter.",
        ("tests/test_pithouse_presets.py",),
    ),
    PolicyEntry(
        "data/i18n/",
        CATEGORY_FORK_OWNED,
        "Qt6/KDE localization dictionaries (de, fr, es, it, ru, uk).",
        ("tests/test_qt_i18n.py",),
    ),
    PolicyEntry(
        "boxflat/ui_qt/",
        CATEGORY_FORK_OWNED,
        "Qt6/KDE implementation layer; never imports GTK/PyGObject/cairo/trayer.",
    ),
    PolicyEntry(
        "boxflat/curve.py",
        CATEGORY_FORK_OWNED,
        "Fork-owned curve protection/sanitization backend appended as a separate module.",
        ("tests/test_curve_protection.py", "tests/test_hardware_simulation.py"),
    ),
    PolicyEntry(
        "docs/",
        CATEGORY_FORK_OWNED,
        "Fork documentation, including the distribution plan and upstream-sync workflow.",
    ),
    PolicyEntry(
        "flatpak/",
        CATEGORY_FORK_OWNED,
        "Fork Flatpak manifest and pinned Python modules.",
        ("tests/test_project_consistency.py",),
    ),
    PolicyEntry(
        "icons-qt/",
        CATEGORY_FORK_OWNED,
        "Fork Qt icon assets.",
    ),
    PolicyEntry(
        "screens-qt/",
        CATEGORY_FORK_OWNED,
        "Fork Qt screenshots used by AppStream metadata and README.",
    ),
    PolicyEntry(
        "tests/",
        CATEGORY_FORK_OWNED,
        "Fork automated tests (headless; no Moza hardware required).",
    ),
    PolicyEntry(
        "tools/build_source_archive.py",
        CATEGORY_FORK_OWNED,
        "Fork reproducible source archive builder.",
        ("tests/test_source_archive.py",),
    ),
    PolicyEntry(
        "tools/bump_release.py",
        CATEGORY_FORK_OWNED,
        "Updates the canonical fork version and matching top AppStream release entry together, while refusing reused tags.",
        ("tests/test_release_version.py",),
    ),
    PolicyEntry(
        "tools/build_deb.py",
        CATEGORY_FORK_OWNED,
        "Stages the Qt-only native install into an architecture-independent Debian package with declared runtime dependencies.",
        ("tests/test_deb_package.py",),
    ),
    PolicyEntry(
        "tools/build_apt_repo.py",
        CATEGORY_FORK_OWNED,
        "Generates and GPG-signs the static GitHub Pages APT repository for qBoxflat .deb packages.",
        ("tests/test_apt_repo.py",),
    ),
    PolicyEntry(
        "tools/build_rpm_repo.py",
        CATEGORY_FORK_OWNED,
        "Generates and GPG-signs the static GitHub Pages RPM repositories (Fedora and openSUSE) for qBoxflat.",
        ("tests/test_repo_builders.py",),
    ),
    PolicyEntry(
        "tools/build_arch_repo.py",
        CATEGORY_FORK_OWNED,
        "Generates and GPG-signs the static GitHub Pages Arch Linux pacman repository for qBoxflat.",
        ("tests/test_repo_builders.py",),
    ),
    PolicyEntry(
        "tools/build_rpm.py",
        CATEGORY_FORK_OWNED,
        "Builds a Qt-only noarch RPM and derives Requires from the host RPM owners of installed Python modules.",
        ("tests/test_rpm_package.py",),
    ),
    PolicyEntry(
        "PKGBUILD",
        CATEGORY_FORK_OWNED,
        "AUR qboxflat-git package stages the Qt-only native install and declares Arch runtime dependencies.",
        ("tests/test_project_consistency.py",),
    ),
    PolicyEntry(
        ".SRCINFO",
        CATEGORY_FORK_OWNED,
        "Generated AUR metadata for the qboxflat-git PKGBUILD.",
        ("tests/test_project_consistency.py",),
    ),
    PolicyEntry(
        "snap/",
        CATEGORY_FORK_OWNED,
        "Snapcraft definition and launcher for the Qt-only qBoxflat snap.",
        ("tests/test_project_consistency.py",),
    ),
    PolicyEntry(
        "packaging/debian/copyright",
        CATEGORY_FORK_OWNED,
        "Machine-readable GPL-3 copyright and license metadata installed in the Debian package.",
        ("tests/test_deb_package.py",),
    ),
    PolicyEntry(
        "tools/check_project.py",
        CATEGORY_FORK_OWNED,
        "Fork mandatory verification gate.",
        ("tests/test_project_consistency.py",),
    ),
    PolicyEntry(
        "tools/upstream_baseline.json",
        CATEGORY_FORK_OWNED,
        "Recorded upstream commit/version of the last completed upstream sync.",
        ("tests/test_upstream_policy.py",),
    ),
    PolicyEntry(
        "tools/upstream_policy.py",
        CATEGORY_FORK_OWNED,
        "Single source of truth for fork/upstream file ownership and regression tests.",
        ("tests/test_upstream_policy.py",),
    ),
    PolicyEntry(
        "tools/upstream_sync.py",
        CATEGORY_FORK_OWNED,
        "Upstream fetch/merge/report and baseline recording tool.",
        ("tests/test_upstream_sync.py",),
    ),
    PolicyEntry(
        ".github/workflows/ci.yml",
        CATEGORY_FORK_OWNED,
        "Fork CI: verification gate, AppStream validation, source archive and Flatpak build.",
        ("tests/test_project_consistency.py",),
    ),
    PolicyEntry(
        ".github/workflows/release.yml",
        CATEGORY_FORK_OWNED,
        "Fork release workflow for tag-driven GitHub Releases.",
        ("tests/test_project_consistency.py",),
    ),
    # ------------------------------------------------------------------
    # Integration seams in upstream files (merge both sides; keep seam)
    # ------------------------------------------------------------------
    PolicyEntry(
        "entrypoint.py",
        CATEGORY_INTEGRATION_SEAM,
        "Qt-first CLI routing, fork data paths and reverse GTK-launch guard; preserve upstream GTK development branch.",
        ("tests/test_qt_runtime.py",),
    ),
    PolicyEntry(
        "boxflat/widgets/__init__.py",
        CATEGORY_INTEGRATION_SEAM,
        "Selects Qt widget shims when BOXFLAT_UI=qt; new upstream widgets must also be exported from ui_qt.widgets.",
        ("tests/test_qt_runtime.py", "tests/test_qt_widgets.py"),
    ),
    PolicyEntry(
        "boxflat/panels/settings_panel.py",
        CATEGORY_INTEGRATION_SEAM,
        "Qt SettingsPanel override and guarded GTK import; mirror upstream base-panel API changes in ui_qt.settings_panel.",
        ("tests/test_qt_app.py", "tests/test_qt_runtime.py"),
    ),
    PolicyEntry(
        "boxflat/panels/home.py",
        CATEGORY_INTEGRATION_SEAM,
        "Qt About dialog branding and sidebar About button placement; keep upstream wheel/pedal logic intact.",
        ("tests/test_qt_widgets.py", "tests/test_qt_app.py"),
    ),
    PolicyEntry(
        "boxflat/panels/others.py",
        CATEGORY_INTEGRATION_SEAM,
        "Qt native/Flatpak autostart handling, Qt tray icon and language selectors, and guarded GTK/Xdp imports; upstream autostart logic stays in GTK branch.",
        ("tests/test_qt_app.py",),
    ),
    PolicyEntry(
        "boxflat/panels/presets.py",
        CATEGORY_INTEGRATION_SEAM,
        "Qt preset notifications, import dialog, tray refresh hook and guarded Gio import.",
        ("tests/test_qt_app.py", "tests/test_hardware_simulation.py"),
    ),
    # ------------------------------------------------------------------
    # Shared patches: intentional functional changes to shared backend
    # ------------------------------------------------------------------
    PolicyEntry(
        "boxflat/panels/handbrake.py",
        CATEGORY_SHARED_PATCH,
        "CurveGuard integration for handbrake response-curve clamping/repair; apply upstream handbrake changes underneath.",
        ("tests/test_curve_protection.py", "tests/test_hardware_simulation.py"),
    ),
    PolicyEntry(
        "boxflat/panels/pedals.py",
        CATEGORY_SHARED_PATCH,
        "CurveGuard integration for throttle/brake/clutch response curves; preserve upstream pedal controls and presets.",
        ("tests/test_curve_protection.py", "tests/test_hardware_simulation.py"),
    ),
    PolicyEntry(
        "boxflat/preset_handler.py",
        CATEGORY_SHARED_PATCH,
        "Sanitizes response curves when loading/saving presets via boxflat.curve; port upstream preset changes around the wrapper calls.",
        ("tests/test_curve_protection.py", "tests/test_presets_io.py", "tests/test_hardware_simulation.py"),
    ),
    PolicyEntry(
        "boxflat/process_handler.py",
        CATEGORY_SHARED_PATCH,
        "Handles flatpak-spawn/ps failures and timeouts in _ps_flatpak() so the per-game preset process list degrades safely to empty.",
        ("tests/test_process_handler.py",),
    ),
    PolicyEntry(
        "boxflat/serial_handler.py",
        CATEGORY_SHARED_PATCH,
        "Falls back to threading.Thread + queue.Queue when multiprocessing SemLock (/dev/shm/sem.*) is blocked by strict sandboxes such as Snap.",
        ("tests/test_hardware_simulation.py", "tests/test_qt_udev.py"),
    ),
    PolicyEntry(
        "udev/99-boxflat.rules",
        CATEGORY_SHARED_PATCH,
        "Uses ACTION==\"add|change\" so package-manager udevadm trigger applies permissions immediately to already-connected Moza devices; check on upstream merges or udev regressions.",
        ("tests/test_project_consistency.py",),
    ),
)

_EXACT_POLICY = {
    entry.path: entry for entry in FILE_POLICY if not entry.is_prefix
}
_PREFIX_POLICY = sorted(
    (entry for entry in FILE_POLICY if entry.is_prefix),
    key=lambda entry: len(entry.path),
    reverse=True,
)


def normalize_path(path: str) -> str:
    """Normalize a repository-relative POSIX path for policy matching."""
    normalized = path.replace("\\", "/")
    while normalized.startswith("./"):
        normalized = normalized[2:]
    return normalized.lstrip("/")


def classify_path(path: str) -> PolicyEntry | None:
    """Return the policy entry for ``path`` or None for upstream-owned files."""
    normalized = normalize_path(path)
    exact = _EXACT_POLICY.get(normalized)
    if exact is not None:
        return exact
    for entry in _PREFIX_POLICY:
        if normalized == entry.path[:-1] or normalized.startswith(entry.path):
            return entry
    return None


def baseline_path(root: Path = ROOT) -> Path:
    return Path(root) / BASELINE_RELATIVE_PATH


def load_baseline(root: Path = ROOT) -> dict[str, str]:
    path = baseline_path(root)
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Upstream baseline must be a JSON object")
    return data


def write_baseline(
    root: Path,
    commit: str,
    version: str,
    synced_at: str | None = None,
) -> dict[str, str]:
    """Write the recorded upstream baseline JSON file."""
    data = {
        "upstream_commit": commit.strip(),
        "upstream_version": version.strip(),
        "synced_at": synced_at or date.today().isoformat(),
    }
    path = baseline_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return data


def baseline_errors(root: Path = ROOT) -> list[str]:
    """Validate the recorded baseline file and its version consistency."""
    errors: list[str] = []
    path = baseline_path(root)
    if not path.is_file():
        return [f"Missing upstream baseline file: {BASELINE_RELATIVE_PATH}"]
    try:
        data = load_baseline(root)
    except Exception as exc:
        return [f"Invalid upstream baseline JSON: {exc}"]

    commit = str(data.get("upstream_commit", ""))
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        errors.append(f"Invalid upstream baseline commit: {commit!r}")

    version = str(data.get("upstream_version", "")).strip()
    if not re.fullmatch(r"v\d+\.\d+\.\d+(?:[-+][A-Za-z0-9._-]+)?", version):
        errors.append(f"Invalid upstream baseline version: {version!r}")

    synced_at = str(data.get("synced_at", "")).strip()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", synced_at):
        errors.append(f"Invalid upstream baseline synced_at date: {synced_at!r}")
    else:
        try:
            date.fromisoformat(synced_at)
        except ValueError:
            errors.append(f"Invalid upstream baseline synced_at date: {synced_at!r}")

    version_file = Path(root) / "data" / "version"
    if version_file.is_file():
        current_version = version_file.read_text(encoding="utf-8").strip()
        if version and current_version != version:
            errors.append(
                "Upstream baseline version mismatch: "
                f"data/version={current_version!r} vs {BASELINE_RELATIVE_PATH}={version!r}"
            )
    return errors


def policy_errors(root: Path = ROOT) -> list[str]:
    """Validate policy definitions, referenced test files, and baseline metadata."""
    errors: list[str] = []
    root = Path(root)

    seen: set[str] = set()
    for entry in FILE_POLICY:
        normalized = normalize_path(entry.path)
        if normalized in seen:
            errors.append(f"Duplicate upstream policy path: {entry.path}")
        seen.add(normalized)
        if entry.category not in CATEGORIES:
            errors.append(f"Unknown policy category for {entry.path}: {entry.category}")
        if not entry.reason.strip():
            errors.append(f"Missing policy reason for {entry.path}")
        if entry.category in CATEGORIES_REQUIRING_TESTS and not entry.tests:
            errors.append(f"Policy entry {entry.path} ({entry.category}) must reference a regression test")
        for test_rel in entry.tests:
            if not (root / test_rel).is_file():
                errors.append(f"Policy entry {entry.path} references missing test: {test_rel}")
        target = root / entry.path
        if entry.is_prefix:
            if not target.is_dir():
                errors.append(f"Policy directory does not exist: {entry.path}")
        elif not target.is_file():
            errors.append(f"Policy file does not exist: {entry.path}")

    errors.extend(baseline_errors(root))
    return errors
