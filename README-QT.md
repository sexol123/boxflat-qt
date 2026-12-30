# qBoxflat Development and Packaging Guide

This document describes the architecture, development workflow, packaging, release process, and upstream synchronization rules for the standalone **qBoxflat** fork (`io.github.sexol123.qBoxflat`). The first Qt-only distribution release was `0.2.0`.

## Project layout

- `entrypoint.py` — CLI entrypoint (`--local`, `--dry-run`, `--data-path`, `--flatpak`, `--custom`, `--autostart`, `--ui auto|qt|gtk`, `--demo`). The default UI is always Qt.
- `boxflat/ui_qt/` — Qt6 / KDE Plasma implementation:
  - `branding.py` — single source of truth for fork name, version, app IDs, install paths, and project URLs.
  - `app.py` — main window, tray, lifecycle, udev checks, conflict handling.
  - `runtime.py` — main-thread dispatch, KDE/Breeze palette stylesheet and icon theme helpers, Pango-to-Qt HTML conversion.
  - `widgets.py` — Qt implementations of the upstream `Boxflat*Row`/dialog widgets plus minimal `Adw`/`Gtk` shims used by shared panels.
  - `settings_panel.py` — shared panel base for the Qt frontend.
  - `conflicts.py` — GTK Boxflat process, `io.github.lawstorant.boxflat` D-Bus name, and autostart conflict detection/cleanup (cleanup disabled in Flatpak), plus `is_snap_environment()` and `get_packaging_edition()`.
  - `connection.py` — Qt connection manager wrapper with USB-latched disconnect debouncing.
  - `single_instance.py` — atomic `flock` + Unix socket single-instance guard (Flatpak uses `$XDG_RUNTIME_DIR/app/$FLATPAK_ID`).
  - `udev.py` — Flatpak/Snap device-access checks (`/dev/uinput` for Flatpak, connected `/dev/ttyACM*` + `snapctl is-connected` for Snap) and copyable host setup commands (no `pkexec`).
  - `presets_io.py` — bundled preset seeding, validated YAML import, and Base/Game preset classification helpers.
  - `flatpak_portal.py` — XDG Background portal autostart helper for Flatpak via `gdbus`.
- `boxflat/` — upstream shared Moza backend and 14 panels. GTK-only `boxflat/app.py` and `boxflat/widgets/*.py` remain in the repository for upstream compatibility but are excluded from installed Qt-only copies. Fork-owned modifications to shared backend modules (e.g. `boxflat/process_handler.py` Flatpak error handling, `boxflat/serial_handler.py` Snap thread fallback) and `udev/99-boxflat.rules` (`ACTION=="add|change"`) must stay declared in `tools/upstream_policy.py`.
- `qboxflat.sh` — installed launcher (`/usr/bin/qboxflat`), switches to `/app/share/qboxflat/entrypoint.py --flatpak` inside Flatpak and always passes `--ui qt`.
- `boxflat.sh` — upstream GTK launcher, kept for source compatibility only and never installed by this fork.
- `install.sh` — native Qt-only installer/uninstaller and Flatpak staging builder:
  - default native install into `/usr/share/qboxflat`;
  - `add-prefix <DIR>` for staged installs without root;
  - `flatpak` layout mode (`<prefix>/bin`, `<prefix>/share`) used by the Flatpak manifest;
  - `no-udev` skips host udev rule installation/reload;
  - `remove` uninstalls only qBoxflat paths and cleans legacy Qt-only layout when safe;
  - `--qt-only` remains a compatibility no-op because installation is always Qt-only.
- `flatpak/io.github.sexol123.qBoxflat.yml` — Flatpak manifest targeting `org.kde.Platform` / `org.kde.Sdk` 6.11 and `com.riverbankcomputing.PyQt.BaseApp` 6.11.
- `flatpak/python3-requirements.yaml` — pinned Flatpak modules for `evdev`, `pyserial`, `PyYAML`, and `psutil`.
- `io.github.sexol123.qBoxflat.desktop` and `io.github.sexol123.qBoxflat.metainfo.xml` — Qt application desktop entry and AppStream metadata.
- `data/autostart-qboxflat.desktop` — XDG autostart template (`Exec=qboxflat --autostart`).
- `docs/qt-only-distribution-plan.md` — agreed distribution plan for the 0.2.0 release.
- `docs/upstream-sync.md` — normative upstream sync runbook, Qt-only pruning boundary, and fork-extension/change-ownership policy.
- `.github/workflows/ci.yml` and `.github/workflows/release.yml` — checks, source archive, Flatpak build/smoke test, and tag-driven release publishing.
- `snap/snapcraft.yaml` and `snap/qboxflat-snap` — strict-confinement `core24` Snap definition (`amd64`, `snapd` autostart) and wrapper script.
- `PKGBUILD` and `.SRCINFO` — Arch Linux / AUR `qboxflat-git` recipe (depends on `qt6-svg` and `hicolor-icon-theme`).
- `tools/build_deb.py`, `tools/build_rpm.py`, and `tools/bump_release.py` — DEB/RPM package builders and synchronized release version bumper (`branding.py`, `metainfo.xml`, `snapcraft.yaml`).
- `tools/check_project.py` — mandatory project verification gate.
- `tools/convert_pithouse_presets.py` — MOZA Pit House (`.mzpreset` / `preset.json`) to Boxflat YAML preset converter.
- `tools/build_source_archive.py` — deterministic source tarball and SHA-256 checksum builder.
- `tools/upstream_baseline.json` — recorded upstream commit/version/date of the last completed synchronization.
- `tools/upstream_policy.py` — single source of truth for fork/upstream file ownership categories, reasons, and required regression tests.
- `tools/upstream_sync.py` — fetch/report/merge upstream and record the new baseline while flagging overlapping or unclassified changes.

## Architecture and Qt-only rules

- The Qt frontend reuses 100% of the upstream Moza protocol backend and all 14 panels without duplicating hardware logic.
- Qt startup must never import `gi`, PyGObject, `cairo`, `trayer`, or GTK. The Qt startup path and installer staging tests enforce this.
- Keep all core backend modules (`boxflat/*.py` except `app.py`) free of UI toolkit imports, and keep the pure device panels free of direct GTK/Qt imports so `git merge upstream/main` stays clean. `tools/check_project.py` discovers new upstream backend/panel modules automatically.
- Every fork edit to an upstream file must be declared in `tools/upstream_policy.py` with a category, reason, and regression tests where required; prefer isolated modules in `boxflat/ui_qt/` and narrow guarded seams. See `docs/upstream-sync.md`.
- The native config path stays `~/.config/boxflat`. Do not change it: it preserves existing settings and presets from upstream Boxflat and earlier Qt preview builds.
- Native installed data lives at `/usr/share/qboxflat/data`; Flatpak uses `/app/share/qboxflat/data`. Both are derived from `boxflat/ui_qt/branding.py`.
- Qt and AppStream identity is `io.github.sexol123.qBoxflat`; upstream GTK identity `io.github.lawstorant.boxflat` is kept only for conflict detection and source compatibility.

## Development dependencies

Use system PyQt6 packages on KDE Plasma so Qt loads `KDEPlatformTheme` and the Breeze style:

```bash
# Debian / Ubuntu / PikaOS
sudo apt install python3-pyqt6 python3-serial python3-yaml python3-evdev python3-psutil appstream

# Arch Linux
sudo pacman -S python-pyqt6 qt6-svg python-pyserial python-yaml python-evdev python-psutil appstream
```

Run locally:

```bash
python3 entrypoint.py --local --ui qt
python3 entrypoint.py --local --ui qt --dry-run --demo
```

## Testing

Every new module, helper, widget, installer behavior, or packaging change must have automated tests under `tests/` that run headlessly (`QT_QPA_PLATFORM=offscreen`) without Moza hardware.

Run the mandatory gate before every commit:

```bash
python3 tools/check_project.py
```

The gate checks required files, version sync between `branding.py` and Qt AppStream metadata, shell syntax, Python compilation, architecture purity, upstream baseline/policy consistency (including every tracked/staged change since the recorded baseline being classified in `tools/upstream_policy.py`; stage new files with `git add` before running it), Qt security AST rules (no `eval`/`exec`/unsafe YAML/`shell=True`), YAML validity, Flatpak metadata consistency, bundled presets against `data/serial.yml`, HTTPS URLs, and the full test suite.

Also validate AppStream metadata directly:

```bash
appstreamcli validate --no-net io.github.sexol123.qBoxflat.metainfo.xml
```

Relevant test files:

- `tests/test_qt_runtime.py` — backend routing, thread marshaling, icon themes, KDE stylesheet, CLI routing.
- `tests/test_qt_app.py` — app lifecycle, installer staging/migration/removal, Flatpak layout, Qt-only startup without GTK imports, portal autostart, Flatpak device-access/udev copy-command checks.
- `tests/test_qt_conflicts.py` — GTK/Qt process, D-Bus name, and autostart conflict detection for new paths and app IDs, including Flatpak warning-only behavior.
- `tests/test_process_handler.py` — Flatpak `flatpak-spawn` process-listing error handling.
- `tests/test_single_instance.py` — single-instance socket paths (native and Flatpak runtime directory) and locking.
- `tests/test_flatpak_portal.py` — XDG Background portal command building and error handling.
- `tests/test_qt_branding.py` — fork identity, version formatting, paths, URLs.
- `tests/test_source_archive.py` — deterministic source archive and checksum generation.
- `tests/test_project_consistency.py` — metadata, Flatpak manifest/workflows, README, wrapper, and upstream-policy documentation consistency.
- `tests/test_upstream_policy.py` — baseline validation, policy category/classification rules, referenced tests, and unclassified-change detection.
- `tests/test_upstream_sync.py` — overlap reports, conflict hints, upstream fetch/merge/baseline recording, and policy violations in temporary git repositories.

## Native installation and staging

For a one-line native setup on apt, dnf, or pacman based systems, run as your regular user:

```bash
curl -fsSL https://raw.githubusercontent.com/sexol123/qBoxflat/main/quick-install.sh | bash
```

It installs the system dependencies, downloads the latest source from `main`, installs qBoxflat, and starts it. The script requests sudo when needed.

Default install (Qt-only):

```bash
./install.sh
```

The script requests `sudo` automatically for native install/remove. It installs `qboxflat`, `/usr/share/qboxflat`, the desktop entry, AppStream metadata, icon, udev rule, and docs. Classic GTK `/usr/bin/boxflat` and shared GTK paths are never installed or removed.

Staging without root or host udev side effects:

```bash
./install.sh add-prefix /tmp/boxflat-stage no-udev
```

Legacy migration behavior:

- Earlier qBoxflat forks used the Boxflat-Qt name (`/usr/share/boxflat-qt`, `/usr/bin/boxflat-qt`, `io.github.sexol123.boxflat-qt.desktop` / icon / metainfo, `/usr/share/doc/boxflat-qt`, and `boxflat-qt` autostart files). Install/remove clean those old fork paths safely.
- Earlier Qt preview builds installed Qt files in `/usr/share/boxflat`.
- On install, `/usr/share/boxflat/icons-qt` is removed; if `/usr/bin/boxflat` is absent and `/usr/share/boxflat/entrypoint.py` exists, the legacy Qt-only tree is removed.
- If classic GTK `/usr/bin/boxflat` exists, the shared `/usr/share/boxflat` tree is preserved; only the legacy `icons-qt` subdirectory is cleaned.
- On remove, qBoxflat paths are deleted; the shared udev rule is kept when `/usr/bin/boxflat` is present.

## Flatpak build

The manifest targets KDE runtime 6.11 and PyQt BaseApp 6.11 because BaseApp 6.12 is not yet published (the 6.12 branch currently carries a 6.11 manifest). Keep the manifest, CI, and release workflows on the same version unless `com.riverbankcomputing.PyQt.BaseApp` changes availability.

Local build (requires `flatpak` and `flatpak-builder`):

```bash
flatpak remote-add --user --if-not-exists flathub https://flathub.org/repo/flathub.flatpakrepo
flatpak install --user -y flathub \
  org.kde.Sdk//6.11 \
  org.kde.Platform//6.11 \
  com.riverbankcomputing.PyQt.BaseApp//6.11

mkdir -p flatpak-build-dir flatpak-repo dist
(
  cd flatpak
  flatpak-builder --user --force-clean --repo=../flatpak-repo \
    ../flatpak-build-dir io.github.sexol123.qBoxflat.yml
)
flatpak build-bundle flatpak-repo dist/qboxflat-flatpak.flatpak io.github.sexol123.qBoxflat
```

The manifest runs `install.sh add-prefix "${FLATPAK_DEST}" flatpak no-udev`, installs no host udev rules, and grants only the required sandbox permissions:

- Wayland/X11 display and IPC;
- `--device=all` for Moza `/dev/ttyACM*` and `/dev/uinput`;
- `--persist=.config` to keep sandboxed settings/presets across updates;
- `org.freedesktop.Flatpak` for host process listing (automatic per-game presets);
- `io.github.lawstorant.boxflat` to detect a running classic GTK Boxflat via its session D-Bus name;
- `org.kde.StatusNotifierWatcher` and `org.freedesktop.Notifications` for tray and notifications.

Flatpak autostart uses the XDG Background portal (`boxflat/ui_qt/flatpak_portal.py` via `gdbus`), not GTK `Xdp` bindings. Inside Flatpak, conflict detection only warns: host autostart cleanup and process termination are disabled.

Flatpak device access is checked directly at startup: qBoxflat verifies read/write access to `/dev/uinput` and connected Moza `/dev/ttyACM*` devices. If access is missing, it shows the host udev command with a **Copy** button and never uses `pkexec`; see the main README's **Flatpak udev rule** section.

Planned manual verification on a KDE Plasma 6 desktop:

- Wayland taskbar/window icon matches `io.github.sexol123.qBoxflat.desktop`;
- tray icon and background mode work;
- Breeze Light/Dark and accent colour adjustments are respected;
- real Moza hardware connects and writes settings;
- preset import works through the portal file chooser;
- Flatpak autostart toggles through the Background portal;
- native udev rule detection works, and Flatpak device-access check/copy command appears when permissions are missing;
- D-Bus conflict warning with classic GTK Boxflat (`io.github.lawstorant.boxflat`) works, with native cleanup and Flatpak warning-only behavior.

## Snap, DEB, RPM, and AUR packaging

```bash
# Snap (strict core24, amd64; run from repo root)
snapcraft pack

# Architecture-independent Debian package
python3 tools/build_deb.py --output-dir dist

# Architecture-independent RPM package (inside Fedora/openSUSE)
python3 tools/build_rpm.py --output-dir dist
```

For Arch Linux / AUR, `PKGBUILD` and `.SRCINFO` live at the repository root and can be tested locally with `makepkg -si`.

## Versioning and release process

**Git Flow (solo-dev):** develop features/fixes on `feat/*` and `fix/*` branches off `dev` without bumping `FORK_VERSION`. When ready for a release, branch `release/<version>` from `dev`, run `tools/bump_release.py`, verify, merge into `main` + tag `v<version>`, and merge back into `dev`.

- `boxflat/ui_qt/branding.py` (`FORK_VERSION`) is the canonical fork release version.
- Upstream core version: stored in `data/version` (used by the shared panels and upstream metadata), separate from the fork release version.
- The first Qt AppStream `<release>` entry must match `FORK_VERSION`; `tools/check_project.py` enforces this.
- UI version labels show both the fork and upstream versions.

Prepare a release version and AppStream entry together with:

```bash
git fetch --tags
python3 tools/bump_release.py 0.3.0 \
  --note "Describe the release change" \
  --note "Add another release note if needed"
```

This updates `FORK_VERSION` and prepends a dated AppStream release entry. It refuses to reuse a tag present locally, so fetch tags first. README instructions and build artifact names are version-neutral or derived from the canonical version. Keep release notes specific; do not edit the existing historical AppStream entries.

After the version bump is merged to `main`, push a matching `v<VERSION>` tag. `.github/workflows/release.yml` verifies the tag against `FORK_VERSION`, then builds and publishes:

- a versioned source archive and `.sha256` from `tools/build_source_archive.py`;
- an architecture-independent Debian package from `tools/build_deb.py`;
- Fedora and openSUSE RPM packages from `tools/build_rpm.py`;
- a Snap package from `snap/snapcraft.yaml`;
- a versioned Flatpak bundle;
- `SHA256SUMS` covering the archive, DEB, RPMs, Snap, and Flatpak.

The workflow validates AppStream metadata, runs `tools/check_project.py`, builds DEB/RPM/Snap/Flatpak packages, runs package smoke tests, signs RPMs, generates checksums, and publishes the GitHub Release. Before a release, configure GitHub Actions secrets `RPM_SIGNING_KEY` (ASCII-armored private key) and `RPM_SIGNING_KEY_ID` (full fingerprint). CI checks Debian packages on Debian Sid and Ubuntu 26.04 LTS/26.10, RPMs on Fedora and openSUSE Tumbleweed, and the AUR PKGBUILD on Arch Linux. Never move or reuse a release tag; prepare a new version instead.

Do **not** create tags or publish releases without explicit approval. The source archive builder is deterministic: repeated builds from the same git tree produce identical bytes and SHA-256 checksums. It excludes the upstream GTK `screens/` directory (kept in git for clean upstream merges); no screenshots or GTK assets are installed by `install.sh` or included in the Flatpak payload.

## Upstream synchronization and fork extensions

Full runbook and policy: **`docs/upstream-sync.md`**. Keep `upstream` pointing to `https://github.com/Lawstorant/boxflat.git`:

```bash
# 1. Fetch upstream and inspect overlaps, new files, and policy status
python3 tools/upstream_sync.py

# 2. Merge and record the new baseline (on conflicts: resolve, then
#    `git add ...`, `python3 tools/upstream_sync.py --record-baseline --no-fetch`,
#    `git add tools/upstream_baseline.json`, `git commit --no-edit`)
python3 tools/upstream_sync.py --merge

# 3. Review/prune Qt-only payload, update policy/docs, then verify
python3 tools/upstream_sync.py --no-fetch
python3 tools/check_project.py
appstreamcli validate --no-net io.github.sexol123.qBoxflat.metainfo.xml
```

Key rules:

- The git tree keeps upstream GTK sources for merge cleanliness, but `install.sh` stages only the Qt-only payload (no `boxflat/app.py`, GTK widgets, GTK desktop/metainfo/icon, `screens/`, `screens-qt/`, `boxflat.sh`, `data/style.css`, `data/autostart.desktop`, `__pycache__`, or `.pyc`); tests enforce the staged contents and GTK-free Qt startup. The release source archive also drops upstream GTK `screens/`.
- `tools/upstream_baseline.json` records the last synced upstream commit/version. Every path that differs from that baseline must be classified in `tools/upstream_policy.py` as `fork-owned`, `integration-seam`, `shared-patch`, or `fork-replaced`, with a reason and regression tests where required; unclassified changes fail `tools/check_project.py`.
- Prefer fork-owned modules (`boxflat/ui_qt/` or a new pure module such as `boxflat/curve.py`) over edits to upstream files. Inside upstream panels, use minimal `BOXFLAT_UI == "qt"` seams that leave the upstream GTK path intact; put shared correctness fixes (e.g. `CurveGuard`, Flatpak process-listing error handling in `boxflat/process_handler.py`, Snap `SerialHandler` thread fallback in `boxflat/serial_handler.py`, `ACTION=="add|change"` in `udev/99-boxflat.rules`) only in the declared shared-patch entries and cover them with tests.
- During merges, upstream-owned conflicts should be resolved with upstream's version (`git checkout --theirs -- <path>`) and Qt behavior added through `boxflat/ui_qt/` or a newly declared seam. Fork-replaced files keep ours and manually port applicable upstream changes.
- `data/version` tracks the upstream core release (currently `v1.37.2`), not the fork version; the recorded baseline version must match it.
- `boxflat/panels/others.py` keeps the custom-command database URL pointing at the matching upstream `Lawstorant/boxflat` tag derived from `data/version`, because it documents the upstream serial command set.
