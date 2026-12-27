---
name: boxflat-qt-workflow
description: >-
  Development, architecture, version/URL/script inventory, testing, Flatpak and
  release packaging, upstream sync, and verification workflow for the standalone
  Boxflat-Qt fork (/home/serhii/Boxflat-qt). Use before making changes, adding
  Qt UI modules, updating versions/URLs/scripts, syncing upstream, or preparing
  commits/releases.
---

# Boxflat-Qt — Project Workflow & Consistency Reference

## 1. Canonical Repositories, Remotes & Upstream Sync

- **Upstream repository:** `https://github.com/Lawstorant/boxflat.git` (remote: `upstream`)
- **Upstream baseline:** `v1.37.2` (branch `main`)
- **Fork name & repository (`origin`):** `Boxflat-Qt` (`https://github.com/sexol123/boxflat-qt`, centralized in `boxflat/ui_qt/branding.py`)
- **Fork release version:** `0.2.0` (first standalone Qt-only distribution release; tag `v0.2.0` only with explicit approval)
- **AppStream / desktop / Flatpak ID:** `io.github.sexol123.boxflat-qt`
- **Upstream GTK ID:** `io.github.lawstorant.boxflat` (kept only for conflict detection and source compatibility)
- **License:** `GPL-3.0-only` (upstream copyright: Tomasz Pakuła; keep license and original copyright headers intact on modified files).
- **Upstream-friendly merge policy & sync workflow (CRITICAL — full runbook in `docs/upstream-sync.md`):**
  - Keep **core backend modules** (`boxflat/*.py` except `app.py`) untouched unless strictly necessary.
  - Keep the **pure device panels** (`base.py`, `dash.py`, `generic.py`, `handbrake.py`, `h_pattern.py`, `hub.py`, `pedals.py`, `sequential.py`, `stalks.py`, `wheel.py`, `wheel_old.py`) free of direct GTK/Qt imports so `git merge upstream/main` stays nearly conflict-free; `tools/check_project.py` discovers new backend/panel modules automatically.
  - Put all new Qt/KDE code in isolated modules (`boxflat/ui_qt/`) or new fork-owned pure modules (`boxflat/curve.py`). GTK code (`boxflat/app.py`, `boxflat/widgets/*.py`, upstream launchers/metadata, `data/style.css`, `data/autostart.desktop`) stays in the repository for upstream compatibility but is pruned from the installed/packaged Qt-only payload.
  - **Recorded baseline & ownership policy:** `tools/upstream_baseline.json` records the last synced upstream commit/version/date; `tools/upstream_policy.py` classifies every path differing from that baseline as `fork-owned`, `integration-seam`, `shared-patch`, or `fork-replaced`, with reason and regression tests (required for seam/shared-patch/replaced). Every other upstream file is upstream-owned and must not be edited; unclassified changes fail `tools/check_project.py`.
  - **Sync commands:** `python3 tools/upstream_sync.py` (fetch + overlap/new-file/policy report), `python3 tools/upstream_sync.py --merge` (merges and records baseline on clean merge), on conflicts resolve per category, `git add`, `python3 tools/upstream_sync.py --record-baseline --no-fetch`, then commit merge. Never leave a merge commit with a stale baseline.
  - **Conflict policy:** upstream-owned -> accept upstream (`git checkout --theirs`) and implement Qt behavior in `boxflat/ui_qt/` or a new declared seam; `fork-owned` -> keep fork; `integration-seam` -> reapply minimal `BOXFLAT_UI == "qt"` seam and run listed tests; `shared-patch` -> merge both preserving documented behavior and run tests; `fork-replaced` -> keep ours and port relevant upstream changes manually.
  - **Fork extension pattern:** new feature in `boxflat/ui_qt/` -> widget shim in `boxflat/ui_qt/widgets.py` -> minimal guarded seam in upstream panel only if unavoidable -> shared patch only if both UIs need backend correctness; always add policy entry + tests + docs, then run report and gate.

---

## 2. Qt-only Architecture & Paths

- **UI:** Qt6 Widgets via system `PyQt6` (not PyPI Qt wheels) so KDE Plasma 6's `KDEPlatformTheme6` and Breeze `QStyle`/`QPalette` load natively. Tests run with `QT_QPA_PLATFORM=offscreen`.
- **Qt is default and only shipped UI:** `entrypoint.py` defaults to `--ui qt`; `resolve_ui_backend("auto")` returns `qt` without probing GTK. Explicit `--ui gtk` exists only for upstream development and is never installed.
- **Qt startup is GTK-free:** must never import `gi`, PyGObject, `cairo`, `trayer`, or GTK. `boxflat/ui_qt/app.py` sets `BOXFLAT_UI=qt` before importing shared panels, and a headless test verifies startup with GTK modules blocked.
- **Native install paths:** `/usr/share/boxflat-qt` (`data` under `/usr/share/boxflat-qt/data`), launcher `/usr/bin/boxflat-qt`.
- **Flatpak paths:** `/app/share/boxflat-qt` (`data` under `/app/share/boxflat-qt/data`).
- **Config path:** `~/.config/boxflat` stays unchanged on native installs to preserve existing presets/settings. Flatpak maps it via `--persist=.config`, with persistent data sandboxed at `~/.var/app/io.github.sexol123.boxflat-qt/.config/boxflat`.
- **Installer is Qt-only:** `install.sh` never installs GTK launchers/icons/metainfo/widgets; it removes `boxflat/app.py` and GTK widget modules from the installed copy and excludes `__pycache__`/`*.pyc`.

---

## 3. Synchronized Versions Inventory

Track and verify all version locations together:

| # | File | Purpose | Current Baseline |
|---|------|---------|------------------|
| 1 | `data/version` | Upstream core version read by UI/panels | `v1.37.2` |
| 2 | `io.github.lawstorant.boxflat.metainfo.xml` | Upstream AppStream metadata (kept source-only) | `v1.37.2` |
| 3 | `boxflat/ui_qt/branding.py` | `FORK_VERSION` (and alias `QT_PORT_VERSION`) | `0.2.0` |
| 4 | `io.github.sexol123.boxflat-qt.metainfo.xml` | Qt AppStream top `<release version="...">` | `0.2.0` |
| 5 | `flatpak/io.github.sexol123.boxflat-qt.yml` | KDE runtime and PyQt BaseApp versions | `6.11` |
| 6 | `.github/workflows/ci.yml` + `release.yml` | Flatpak runtime/BaseApp install and smoke assertions | `6.11`, version `0.2.0` |
| 7 | `requirements-qt.txt` | Qt/KDE + core Python dependencies | `PyQt6>=6.6.0`, `pyserial>=3.5`, etc. |
| 8 | `tools/upstream_baseline.json` | Last synced upstream commit/version/date (must match `data/version`) | commit `b9cc6a0`, upstream `v1.37.2` |

> **GOTCHA (`boxflat/panels/others.py`):** the custom-command database link builds an upstream raw URL from `data/version`:
> `https://raw.githubusercontent.com/Lawstorant/boxflat/refs/tags/{version}/data/serial.yml`
> It intentionally tracks the upstream core version, not `FORK_VERSION`. Do not replace `data/version` with the fork release version without also handling this link.

---

## 4. Scripts, Entrypoints & Packaging Inventory

### Executable scripts & entrypoints

- `entrypoint.py` — CLI (`--local`, `--dry-run`, `--data-path`, `--flatpak`, `--custom`, `--autostart`, `--ui auto|qt|gtk`, `--demo`); defaults to Qt and uses `NATIVE_DATA_PATH` or `FLATPAK_DATA_PATH`.
- `boxflat-qt.sh` — installed wrapper (`/usr/bin/boxflat-qt`); detects Flatpak (`FLATPAK_ID=io.github.sexol123.boxflat-qt` or `/app/share/boxflat-qt/entrypoint.py`), passes `--flatpak` and `--ui qt`.
- `boxflat.sh` — upstream GTK wrapper; kept source-only, never installed by this fork.
- `install.sh` — Qt-only installer/uninstaller:
  - default install to `/usr/share/boxflat-qt`, desktop/icon/AppStream metadata, docs, udev rule `/usr/lib/udev/rules.d/99-boxflat.rules`;
  - `add-prefix <DIR>` allows staging with `/usr` prefix;
  - `flatpak` layout mode installs into `<prefix>/bin` and `<prefix>/share` without udev `/lib`;
  - `no-udev` skips udev rule install and host reload/trigger;
  - `remove` deletes only Boxflat-Qt paths, cleans legacy `/usr/share/boxflat` Qt-only layout when no classic `/usr/bin/boxflat` exists, preserves classic GTK installs and shared udev rule when classic exists;
  - `--qt-only` accepted as compatibility no-op;
  - safe migration removes legacy `/usr/share/boxflat/icons-qt`; removes legacy tree only when `/usr/bin/boxflat` is absent and legacy `entrypoint.py` exists.
- `boxflat/ui_qt/` — Qt6/KDE implementation: `branding.py`, `conflicts.py`, `connection.py`, `flatpak_portal.py`, `presets_io.py`, `runtime.py`, `single_instance.py`, `widgets.py`, `settings_panel.py`, `app.py`.
- `tools/build_source_archive.py` — deterministic `git archive --format=tar.gz` source tarball `boxflat-qt-0.2.0.tar.gz` with prefix `boxflat-qt-0.2.0/` plus `.sha256`; excludes upstream GTK `screens/` (kept in git for merges).
- `tools/check_project.py` — mandatory verification gate (includes upstream policy/baseline diff check).
- `tools/upstream_baseline.json` / `tools/upstream_policy.py` / `tools/upstream_sync.py` — recorded upstream baseline, file-ownership policy + test requirements, and fetch/report/merge/record-baseline tool.
- `tools/check_tooltips.py` — upstream AST tooltip verifier (baseline: 1 known missing tooltip in `boxflat/panels/wheel.py`).

### Packaging, metadata, workflows & docs

- `io.github.sexol123.boxflat-qt.desktop` — Qt desktop entry (`Name=Boxflat-Qt`, `Exec=boxflat-qt`, icon name `io.github.sexol123.boxflat-qt`, `StartupWMClass=io.github.sexol123.boxflat-qt`).
- `io.github.sexol123.boxflat-qt.metainfo.xml` — Qt AppStream metadata (ID, developer, GPL-3.0-only, `screens-qt/` screenshots, release `0.2.0`); validated with `appstreamcli validate --no-net`.
- `flatpak/io.github.sexol123.boxflat-qt.yml` — Flatpak manifest: `org.kde.Platform`/`org.kde.Sdk` 6.11, `com.riverbankcomputing.PyQt.BaseApp` 6.11, command `boxflat-qt`, build via `install.sh add-prefix "${FLATPAK_DEST}" flatpak no-udev`, finish-args for Wayland/X11, `--device=all`, `--persist=.config`, `org.freedesktop.Flatpak`, `org.kde.StatusNotifierWatcher`, `org.freedesktop.Notifications`.
- `flatpak/python3-requirements.yaml` — pinned Flatpak Python deps: `evdev==1.7.1`, `pyserial==3.5`, `PyYAML==6.0.2`, `psutil==6.1.0` (PyQt6 comes from BaseApp, not PyPI).
- `.github/workflows/ci.yml` — AppStream validation, `tools/check_project.py`, source archive, Flatpak build, headless Flatpak smoke test.
- `.github/workflows/release.yml` — on `v*` tag: tag/fork version check, AppStream validation, gate, source archive, Flatpak bundle, smoke test, `SHA256SUMS`, GitHub Release publish. Do not push tags or publish without explicit approval.
- `README.md` — main standalone Boxflat-Qt user documentation (features, screenshots, native/Flatpak install, Flatpak udev rule, migration, troubleshooting, credits/license).
- `README-QT.md` — detailed development, testing, installer, Flatpak build, release, and upstream-sync guide.
- `docs/qt-only-distribution-plan.md` — agreed 0.2.0 distribution plan.
- `docs/upstream-sync.md` — normative upstream sync workflow, Qt-only pruning boundary, fork-extension rules, and conflict cheat sheet.

### Shared data & assets

- `udev/99-boxflat.rules` — udev permissions for Moza `idVendor=="346e"` `ttyACM*` AND `uinput`.
- `icons-qt/scalable/apps/boxflat-qt.svg` — blue KDE Boxflat-Qt source icon; installed to hicolor as `io.github.sexol123.boxflat-qt.svg` so Flatpak exports the launcher icon matching the app ID.
- `icons/scalable/apps/io.github.lawstorant.boxflat.svg` — upstream icon (kept source-only).
- `data/serial.yml`, `data/descriptions.yml`, `data/presets/Default.yml`, `data/presets/Moza R3 - ETS2.yml` — shared backend and bundled presets.
- `data/autostart-qt.desktop` — Qt XDG autostart template (`Exec=boxflat-qt --autostart`); `data/autostart.desktop` stays upgrade-compatible source-only.
- `data/udev-warning-install.txt` / `data/udev-warning-guide.txt` — udev warning text containing Pango markup converted to Qt HTML via `pango_to_qt_html()`.
- `data/style.css` — upstream GTK CSS reference (not installed in Qt-only copy).

---

## 5. External URLs & Hardcoded Addresses

Whenever fork branding, repository URLs, or release versions change, audit every entry below (the verification gate audits HTTPS in listed files):

| File | URL / Pattern | Notes |
|------|---------------|-------|
| `boxflat/ui_qt/branding.py` | `FORK_REPO_URL`, `FORK_ISSUES_URL`, `UPSTREAM_URL`, `UDEV_GUIDE_URL`, `FFB_DRIVER_URL` | Single source of truth for Qt About dialog, README anchor, and udev guide |
| `boxflat/panels/home.py` | Fork branding constants under Qt; upstream URLs in GTK-dev branch | About dialog; Qt branch uses `boxflat.ui_qt.branding` |
| `boxflat/panels/others.py` | `https://raw.githubusercontent.com/Lawstorant/boxflat/refs/tags/{data/version}/data/serial.yml` | Custom commands reference uses upstream core version |
| `boxflat/app.py` | Upstream README udev anchor | GTK-dev-only code, kept source-only |
| `boxflat/ui_qt/widgets.py` | `QtAboutDialog` links | Uses branding constants and passed extra links |
| `io.github.sexol123.boxflat-qt.metainfo.xml` | `https://raw.githubusercontent.com/sexol123/boxflat-qt/qt/screens-qt/*.png`, fork homepage/vcs/bugtracker | Qt AppStream metadata |
| `flatpak/*.yaml` | `https://files.pythonhosted.org/...` pinned sdists/wheel | Flatpak dependency sources |
| `README.md`, `README-QT.md` | Fork/upstream GitHub, upstream Flathub, FFB driver, release docs | Keep all URLs HTTPS |

---

## 6. Known Risks, Edge Cases & Mitigations

1. **Cross-thread UI updates (CRITICAL):** `MozaConnectionManager`, `HidHandler`, and `SerialHandler` invoke callbacks on worker threads. Qt crashes/misbehaves if widgets are mutated off the GUI thread.
   - *Mitigation:* `invoke_main()` marshals callbacks to the Qt GUI thread via custom queued event; tested explicitly.
2. **KDE Breeze integration vs PyPI Qt wheels:** PyPI `PyQt6`/`PySide6` bundles isolated Qt libs that break KDE platform theme/Breeze; Flatpak BaseApp avoids PyPI Qt wheels.
   - *Mitigation:* Use system PyQt6 on native installs and `com.riverbankcomputing.PyQt.BaseApp` in Flatpak; always use `QPalette`-driven styles.
3. **Pango markup in udev warnings:** `data/udev-warning-*.txt` contains Pango `<span bgcolor...><tt>`.
   - *Mitigation:* `pango_to_qt_html()` converts to theme-safe Qt RichText `<code>`/`<p>`; tested against real data files.
4. **Wayland taskbar/window icon:** `setWindowIcon` alone is insufficient on KDE Wayland.
   - *Mitigation:* `QApplication.setDesktopFileName("io.github.sexol123.boxflat-qt")` matches installed desktop file; `app_icon()` falls back to installed `icons-qt`/theme.
5. **Tray/background mode shutdown:** tray can keep process alive on Wayland.
   - *Mitigation:* `QSystemTrayIcon` + `QApplication.setQuitOnLastWindowClosed(False)` only while held; explicit teardown when background mode off (`_on_window_close` -> `_finish_quit`).
6. **Autostart native vs Flatpak:** GTK uses `Xdp`/`XdpGtk4`; Qt Flatpak must not import GTK bindings.
   - *Mitigation:* Native writes `~/.config/autostart/boxflat-qt.desktop` and cleans conflicting GTK autostart; Flatpak uses `boxflat/ui_qt/flatpak_portal.py` requesting `org.freedesktop.portal.Background.RequestBackground` via `gdbus`; errors return False without crashing.
7. **Flatpak runtime availability:** `com.riverbankcomputing.PyQt.BaseApp//6.12` was not published; 6.11 exists alongside KDE 6.11. Keep manifest and workflows on 6.11 unless BaseApp 6.12 becomes available.
8. **Flatpak host udev rule:** sandbox cannot install host rules; document manual host rule for both `ttyACM*` and `uinput`. App checks host `/etc/udev/rules.d` and `/usr/lib/udev/rules.d` via `flatpak-spawn --host`.
9. **Flatpak preset import/filesystem:** config is persisted under sandbox `~/.config/boxflat` via `--persist=.config`; importing external presets uses Qt `QFileDialog` (XDG portal in Flatpak) and copies validated YAML into sandbox config. Verify on desktop.
10. **Serial contention & dual GTK/Qt instances:** both open `/dev/ttyACM*` with `exclusive=False`, causing flicker/disconnects.
    - *Mitigation:* `conflicts.py` detects classic GTK processes (`/usr/bin/boxflat`, `/usr/share/boxflat/entrypoint.py`, `flatpak run io.github.lawstorant.boxflat`) and conflicting autostart files, while recognizing new Qt paths/ID (`/usr/share/boxflat-qt`, `/app/share/boxflat-qt`, `io.github.sexol123.boxflat-qt`, `--ui qt`); startup offers Stop & Clean Up; Qt autostart removes conflicting GTK autostart entries. Reverse guard stops GTK launch when Qt is running (including via socket lock fallback). `QtConnectionManager` debounces transient poll misses while USB attached.
11. **Hidden autostart window handling:** sidebar buttons must not become top-level windows when started hidden; tested.
12. **Hardware-less/headless testing:** all new code must have tests passing with `QT_QPA_PLATFORM=offscreen` and no Moza hardware; `--dry-run --demo` previews all panels.

---

## 7. Mandatory Testing & Verification Gate

**Rule:** Every new module/helper/widget/installer/Flatpak behavior MUST have automated tests in `tests/` under `QT_QPA_PLATFORM=offscreen` without Moza hardware.

Run before every commit (and after every upstream sync):

```bash
python3 tools/upstream_sync.py --no-fetch
python3 tools/check_project.py
appstreamcli validate --no-net io.github.sexol123.boxflat-qt.metainfo.xml
```

`tools/check_project.py` checks:
1. Required project/packaging/docs/upstream-tooling files exist.
2. Fork version sync (`branding.py` `FORK_VERSION` ↔ Qt metainfo top release; `data/version` format).
3. Shell syntax (`sh -n boxflat.sh`, `sh -n boxflat-qt.sh`, `bash -n install.sh`).
4. Python compilation of `entrypoint.py`, `boxflat/`, `tools/`, `tests/`.
5. Architectural purity: core backend modules have zero UI imports; pure device panels (discovered dynamically, including new upstream panels) have zero direct GTK/Qt imports.
6. Upstream sync policy: baseline JSON/date/version validity, policy paths/tests exist, and every tracked/staged change since the recorded upstream baseline is classified in `tools/upstream_policy.py` (unclassified edits fail; stage new files before gating).
7. Qt security AST audit (`boxflat/ui_qt/`): forbids `eval()`, `exec()`, `pickle.loads()`, unsafe `yaml.load()`, `subprocess(..., shell=True)`.
8. YAML validity (`data/serial.yml`, `data/descriptions.yml`, presets, Flatpak manifest/requirements) and bundled presets vs writable `data/serial.yml` commands.
9. Flatpak metadata consistency (ID, command, runtime/BaseApp, required finish-args, module/source, pinned Python deps, AppStream id/launchable).
10. HTTPS URL audit across source/metadata/workflow/README/docs files.
11. Full unittest suite, including Qt widgets/app/runtime/conflicts/connection/portal/branding/source-archive/installer staging & migration tests, project consistency tests, upstream policy/sync tests, and Virtual Moza Hardware Simulator tests (`tests/test_hardware_simulation.py`).

Optional upstream tooltip check (known pre-existing upstream missing tooltip at `boxflat/panels/wheel.py`):
```bash
python3 tools/check_tooltips.py
```
