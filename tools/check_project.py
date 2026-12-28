#!/usr/bin/env python3
"""Project consistency, static audit, and test verification gate for qBoxflat.

Checks:
1. Fork version sync between ``branding.py`` and the Qt AppStream metadata.
2. Shell script syntax checks (``boxflat.sh``, ``qboxflat.sh``, ``install.sh``).
3. Python syntax compilation for ``entrypoint.py``, ``boxflat/``, ``tools/``, ``tests/``.
4. Architectural purity (core backend has zero UI toolkit imports; pure panels have no direct GTK/Qt imports).
5. Upstream sync policy: baseline metadata, policy entries/tests, and every change since the recorded upstream baseline classified in ``tools/upstream_policy.py``.
6. YAML validity of data files and the Flatpak manifest/requirements.
7. Flatpak identity and Qt-only installation metadata consistency.
8. Hardcoded URL inventory verification.
9. Full automated test suite under ``tests/`` (with ``QT_QPA_PLATFORM=offscreen``).

Exit codes:
    0 - all checks and tests passed
    1 - one or more checks or tests failed
"""

from __future__ import annotations

import ast
import os
import py_compile
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import upstream_policy, upstream_sync  # noqa: E402

CORE_BACKEND_FILES = [
    "boxflat/bitwise.py",
    "boxflat/connection_manager.py",
    "boxflat/curve.py",
    "boxflat/description_handler.py",
    "boxflat/generic.py",
    "boxflat/hid_handler.py",
    "boxflat/moza_command.py",
    "boxflat/preset_handler.py",
    "boxflat/process_handler.py",
    "boxflat/serial_handler.py",
    "boxflat/settings_handler.py",
    "boxflat/subscription.py",
]

PURE_PANEL_FILES = [
    "boxflat/panels/base.py",
    "boxflat/panels/dash.py",
    "boxflat/panels/generic.py",
    "boxflat/panels/handbrake.py",
    "boxflat/panels/h_pattern.py",
    "boxflat/panels/hub.py",
    "boxflat/panels/pedals.py",
    "boxflat/panels/sequential.py",
    "boxflat/panels/stalks.py",
    "boxflat/panels/wheel.py",
    "boxflat/panels/wheel_old.py",
]

# Panels that are UI-coupled by design (they host Qt/GTK frontend integration
# seams or dialogs). Every new upstream panel is treated as pure by default
# until explicitly listed here; this catches accidental direct UI imports.
UI_COUPLED_PANELS = {
    "boxflat/panels/__init__.py",
    "boxflat/panels/home.py",
    "boxflat/panels/others.py",
    "boxflat/panels/presets.py",
    "boxflat/panels/settings_panel.py",
}

FORBIDDEN_UI_ROOTS = {"gi", "PyQt6", "PySide6", "cairo"}

SHELL_SCRIPTS = [
    ("sh", "boxflat.sh"),
    ("sh", "qboxflat.sh"),
    ("bash", "install.sh"),
    ("bash", "quick-install.sh"),
]

REQUIRED_FILES = [
    "entrypoint.py",
    "boxflat.sh",
    "qboxflat.sh",
    "install.sh",
    "quick-install.sh",
    "tools/bump_release.py",
    "tools/build_deb.py",
    "tools/build_rpm.py",
    "PKGBUILD",
    ".SRCINFO",
    "snap/snapcraft.yaml",
    "snap/qboxflat-snap",
    "packaging/debian/copyright",
    "requirements-qt.txt",
    "README-QT.md",
    "docs/qt-only-distribution-plan.md",
    "docs/upstream-sync.md",
    "data/version",
    "data/serial.yml",
    "data/descriptions.yml",
    "data/presets/Default.yml",
    "data/presets/Moza R3 - ETS2.yml",
    "data/autostart.desktop",
    "data/autostart-qboxflat.desktop",
    "data/udev-warning-install.txt",
    "data/udev-warning-guide.txt",
    "io.github.lawstorant.boxflat.desktop",
    "io.github.sexol123.qBoxflat.desktop",
    "io.github.lawstorant.boxflat.metainfo.xml",
    "io.github.sexol123.qBoxflat.metainfo.xml",
    "flatpak/io.github.sexol123.qBoxflat.yml",
    "flatpak/python3-requirements.yaml",
    "tools/build_source_archive.py",
    "tools/upstream_baseline.json",
    "tools/upstream_policy.py",
    "tools/upstream_sync.py",
    ".github/workflows/ci.yml",
    ".github/workflows/release.yml",
    "icons/scalable/apps/io.github.lawstorant.boxflat.svg",
    "icons-qt/scalable/apps/qboxflat.svg",
    "udev/99-boxflat.rules",
    "boxflat/ui_qt/__init__.py",
    "boxflat/ui_qt/branding.py",
    "boxflat/ui_qt/conflicts.py",
    "boxflat/ui_qt/udev.py",
    "boxflat/ui_qt/connection.py",
    "boxflat/ui_qt/flatpak_portal.py",
    "boxflat/ui_qt/presets_io.py",
    "boxflat/ui_qt/runtime.py",
    "boxflat/ui_qt/single_instance.py",
    "boxflat/ui_qt/widgets.py",
    "boxflat/ui_qt/settings_panel.py",
    "boxflat/ui_qt/app.py",
    ".agents/skills/qboxflat-workflow/SKILL.md",
    "AGENTS.md",
]

URL_SCAN_FILES = [
    "boxflat/app.py",
    "boxflat/ui_qt/app.py",
    "boxflat/ui_qt/branding.py",
    "boxflat/panels/home.py",
    "boxflat/panels/others.py",
    "io.github.lawstorant.boxflat.metainfo.xml",
    "io.github.sexol123.qBoxflat.metainfo.xml",
    "flatpak/io.github.sexol123.qBoxflat.yml",
    "flatpak/python3-requirements.yaml",
    "README.md",
    "README-QT.md",
    "quick-install.sh",
    "tools/bump_release.py",
    "tools/build_deb.py",
    "docs/upstream-sync.md",
    ".github/workflows/ci.yml",
    ".github/workflows/release.yml",
]

URL_PATTERN = re.compile(r"https?://[^\s\"'<>)]+")


def discovered_core_backend_files() -> list[str]:
    """Return all top-level boxflat modules except the upstream GTK app."""
    discovered = {
        path.relative_to(ROOT).as_posix()
        for path in sorted((ROOT / "boxflat").glob("*.py"))
        if path.name != "app.py"
    }
    return sorted(set(CORE_BACKEND_FILES) | discovered)


def discovered_pure_panel_files() -> list[str]:
    """Return all panel modules not explicitly UI-coupled."""
    discovered = {
        path.relative_to(ROOT).as_posix()
        for path in sorted((ROOT / "boxflat" / "panels").glob("*.py"))
        if path.relative_to(ROOT).as_posix() not in UI_COUPLED_PANELS
    }
    return sorted(set(PURE_PANEL_FILES) | discovered)


def imported_root_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    roots: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                roots.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            roots.add(node.module.split(".")[0])
    return roots


def check_required_files() -> list[str]:
    errors: list[str] = []
    for rel in REQUIRED_FILES:
        if not (ROOT / rel).is_file():
            errors.append(f"Missing required file: {rel}")
    return errors


def fork_version() -> str:
    """Read FORK_VERSION from branding.py without importing PyQt6."""
    branding_file = ROOT / "boxflat" / "ui_qt" / "branding.py"
    tree = ast.parse(branding_file.read_text(encoding="utf-8"), filename=str(branding_file))
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "FORK_VERSION":
                    if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                        return node.value.value
    return ""


def check_version_sync() -> list[str]:
    errors: list[str] = []
    version_file = ROOT / "data" / "version"
    metainfo_file = ROOT / "io.github.sexol123.qBoxflat.metainfo.xml"

    upstream_version = version_file.read_text(encoding="utf-8").strip()
    if not re.match(r"^v\d+\.\d+\.\d+(?:[-+][A-Za-z0-9._-]+)?$", upstream_version):
        errors.append(f"Unexpected upstream version format in data/version: {upstream_version!r}")

    version = fork_version()
    if not re.match(r"^\d+\.\d+\.\d+(?:[-+][A-Za-z0-9._-]+)?$", version):
        errors.append(f"Unexpected fork version format in branding.py: {version!r}")

    tree = ET.parse(metainfo_file)
    releases = tree.getroot().findall("./releases/release")
    if not releases:
        errors.append("No <release> entries found in qBoxflat metainfo.xml")
    else:
        top_release = releases[0].attrib.get("version", "").strip()
        if top_release != version:
            errors.append(
                f"Version mismatch: branding.py={version!r} vs Qt metainfo top release={top_release!r}"
            )
    return errors


def check_shell_scripts() -> list[str]:
    errors: list[str] = []
    for shell, rel in SHELL_SCRIPTS:
        script_path = ROOT / rel
        proc = subprocess.run(
            [shell, "-n", str(script_path)],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            errors.append(f"Shell syntax error in {rel}: {proc.stderr.strip()}")
    return errors


def check_python_syntax() -> list[str]:
    errors: list[str] = []
    py_files: list[Path] = [ROOT / "entrypoint.py"]
    for folder in ("boxflat", "tools", "tests"):
        folder_path = ROOT / folder
        if folder_path.exists():
            py_files.extend(sorted(folder_path.rglob("*.py")))

    for path in py_files:
        try:
            py_compile.compile(str(path), doraise=True)
        except py_compile.PyCompileError as exc:
            errors.append(f"Python syntax error in {path.relative_to(ROOT)}: {exc}")
    return errors


def check_architecture_purity() -> list[str]:
    errors: list[str] = []
    for rel in discovered_core_backend_files():
        path = ROOT / rel
        bad = imported_root_modules(path) & FORBIDDEN_UI_ROOTS
        if bad:
            errors.append(f"Core backend module {rel} imports forbidden UI toolkit(s): {sorted(bad)}")

    for rel in discovered_pure_panel_files():
        path = ROOT / rel
        bad = imported_root_modules(path) & FORBIDDEN_UI_ROOTS
        if bad:
            errors.append(f"Pure panel {rel} imports direct UI toolkit(s): {sorted(bad)}")
    return errors


def check_upstream_policy() -> list[str]:
    """Verify baseline/policy metadata and classify every change since baseline."""
    errors = list(upstream_policy.policy_errors(ROOT))
    errors.extend(upstream_sync.check_baseline_diff(ROOT))
    return errors


def check_yaml_data() -> list[str]:
    errors: list[str] = []
    yaml_targets = [
        "data/serial.yml",
        "data/descriptions.yml",
        "flatpak/io.github.sexol123.qBoxflat.yml",
        "flatpak/python3-requirements.yaml",
    ]
    presets_dir = ROOT / "data" / "presets"
    if presets_dir.is_dir():
        yaml_targets.extend(
            str(p.relative_to(ROOT)) for p in sorted(presets_dir.glob("*.yml"))
        )
    for rel in yaml_targets:
        path = ROOT / rel
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or not data:
                errors.append(f"YAML file {rel} did not parse to a non-empty mapping")
        except Exception as exc:
            errors.append(f"Invalid YAML in {rel}: {exc}")
    return errors


def check_flatpak_metadata() -> list[str]:
    """Verify Qt-only Flatpak identity, runtime, permissions, and dependencies."""
    errors: list[str] = []
    manifest_path = ROOT / "flatpak" / "io.github.sexol123.qBoxflat.yml"
    requirements_path = ROOT / "flatpak" / "python3-requirements.yaml"
    metainfo_path = ROOT / "io.github.sexol123.qBoxflat.metainfo.xml"

    try:
        manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
        requirements = yaml.safe_load(requirements_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return [f"Could not load Flatpak metadata: {exc}"]

    if not isinstance(manifest, dict):
        return ["Flatpak manifest must be a mapping"]
    if manifest.get("id") != "io.github.sexol123.qBoxflat":
        errors.append(f"Unexpected Flatpak id: {manifest.get('id')!r}")
    if manifest.get("command") != "qboxflat":
        errors.append(f"Unexpected Flatpak command: {manifest.get('command')!r}")
    if manifest.get("runtime") != "org.kde.Platform":
        errors.append(f"Flatpak runtime must be org.kde.Platform, got {manifest.get('runtime')!r}")
    if manifest.get("base") != "com.riverbankcomputing.PyQt.BaseApp":
        errors.append("Flatpak must use com.riverbankcomputing.PyQt.BaseApp")

    finish_args = set(manifest.get("finish-args") or [])
    for required_arg in (
        "--socket=wayland",
        "--socket=fallback-x11",
        "--device=all",
        "--talk-name=org.freedesktop.Flatpak",
        "--talk-name=io.github.lawstorant.boxflat",
        "--talk-name=org.kde.StatusNotifierWatcher",
    ):
        if required_arg not in finish_args:
            errors.append(f"Flatpak finish-args missing {required_arg}")

    modules = manifest.get("modules") or []
    if "python3-requirements.yaml" not in modules:
        errors.append("Flatpak manifest must include python3-requirements.yaml")
    app_module = next(
        (m for m in modules if isinstance(m, dict) and m.get("name") == "qboxflat"),
        None,
    )
    if app_module is None:
        errors.append("Flatpak manifest is missing the qboxflat module")

    req_modules = requirements.get("modules", []) if isinstance(requirements, dict) else []
    req_names = {m.get("name") for m in req_modules if isinstance(m, dict)}
    for expected in ("python3-evdev", "python3-pyserial", "python3-PyYAML", "python3-psutil"):
        if expected not in req_names:
            errors.append(f"Flatpak requirements missing {expected}")

    tree = ET.parse(metainfo_path)
    root = tree.getroot()
    if root.findtext("id") != manifest.get("id"):
        errors.append("Qt AppStream id does not match Flatpak app id")
    if root.findtext("launchable") != "io.github.sexol123.qBoxflat.desktop":
        errors.append("Qt AppStream launchable does not match Qt desktop entry")
    return errors


def check_qt_security() -> list[str]:
    """Static AST security audit for our Qt/KDE layer (boxflat/ui_qt/)."""
    errors: list[str] = []
    forbidden_calls = {"eval", "exec"}
    qt_dir = ROOT / "boxflat" / "ui_qt"
    for path in sorted(qt_dir.glob("*.py")):
        rel = path.relative_to(ROOT)
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name) and node.func.id in forbidden_calls:
                    errors.append(f"Forbidden call {node.func.id}() in {rel}:{node.lineno}")
                elif isinstance(node.func, ast.Attribute):
                    if node.func.attr == "load" and isinstance(node.func.value, ast.Name) and node.func.value.id == "yaml":
                        errors.append(f"Unsafe yaml.load() (use yaml.safe_load) in {rel}:{node.lineno}")
                    if node.func.attr == "loads" and isinstance(node.func.value, ast.Name) and node.func.value.id == "pickle":
                        errors.append(f"Unsafe pickle.loads() in {rel}:{node.lineno}")
                    for kw in node.keywords:
                        if kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                            errors.append(f"Unsafe shell=True in {rel}:{node.lineno}")
    return errors


def check_bundled_presets_against_serial() -> list[str]:
    """Ensure every command in bundled presets exists and is writable in data/serial.yml."""
    errors: list[str] = []
    serial_data = yaml.safe_load((ROOT / "data" / "serial.yml").read_text(encoding="utf-8"))
    commands = serial_data.get("commands", {})
    meta_keys = {"BoxflatPresetVersion", "linked-process", "is-default", "hpattern", "stalks"}
    presets_dir = ROOT / "data" / "presets"
    if not presets_dir.is_dir():
        return errors

    for preset_file in sorted(presets_dir.glob("*.yml")):
        pdata = yaml.safe_load(preset_file.read_text(encoding="utf-8"))
        if not isinstance(pdata, dict):
            continue
        for section, values in pdata.items():
            if section in meta_keys:
                continue
            if section not in commands:
                errors.append(f"Unknown section '{section}' in {preset_file.name}")
                continue
            if not isinstance(values, dict):
                errors.append(f"Section '{section}' in {preset_file.name} must be a mapping")
                continue
            for cmd_key in values:
                if cmd_key not in commands[section]:
                    errors.append(f"Unknown command '{section}-{cmd_key}' in {preset_file.name}")
                elif int(commands[section][cmd_key].get("write", -1)) == -1:
                    errors.append(f"Non-writable command '{section}-{cmd_key}' in {preset_file.name}")
    return errors


def audit_urls() -> tuple[int, list[str]]:
    errors: list[str] = []
    total_urls = 0
    for rel in URL_SCAN_FILES:
        path = ROOT / rel
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        urls = URL_PATTERN.findall(text)
        total_urls += len(urls)
        for url in urls:
            if not url.startswith("https://"):
                errors.append(f"Non-HTTPS URL in {rel}: {url}")
    return total_urls, errors


def run_tests() -> list[str]:
    env = os.environ.copy()
    env.setdefault("QT_QPA_PLATFORM", "offscreen")
    env["PYTHONPATH"] = str(ROOT) + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    proc = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
        cwd=str(ROOT),
        env=env,
    )
    if proc.returncode != 0:
        return [f"Unit test suite failed with exit code {proc.returncode}"]
    return []


def main() -> int:
    all_errors: list[str] = []

    checks = [
        ("Required files", check_required_files),
        ("Version sync", check_version_sync),
        ("Shell scripts syntax", check_shell_scripts),
        ("Python syntax", check_python_syntax),
        ("Architecture purity", check_architecture_purity),
        ("Upstream sync policy", check_upstream_policy),
        ("Qt security AST audit", check_qt_security),
        ("YAML data files", check_yaml_data),
        ("Flatpak metadata", check_flatpak_metadata),
        ("Bundled presets vs serial.yml", check_bundled_presets_against_serial),
    ]

    for name, fn in checks:
        errs = fn()
        if errs:
            print(f"[FAIL] {name}")
            for err in errs:
                print(f"  - {err}")
            all_errors.extend(errs)
        else:
            print(f"[PASS] {name}")

    url_count, url_errs = audit_urls()
    if url_errs:
        print(f"[FAIL] URL audit ({url_count} URLs scanned)")
        for err in url_errs:
            print(f"  - {err}")
        all_errors.extend(url_errs)
    else:
        print(f"[PASS] URL audit ({url_count} HTTPS URLs scanned across {len(URL_SCAN_FILES)} files)")

    print("\n--- Running unit tests ---")
    test_errs = run_tests()
    all_errors.extend(test_errs)

    if all_errors:
        print(f"\nFAIL: {len(all_errors)} issue(s) found.")
        return 1

    print("\nPASS: all consistency checks and tests succeeded.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
