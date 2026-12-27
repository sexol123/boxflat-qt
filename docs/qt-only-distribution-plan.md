# Boxflat-Qt 0.2.0 — Qt-only distribution plan

Status: implementation plan for branch `release/qt-only-distribution` (based on `qt` at `59400bc`).

## Fixed decisions

- The GTK frontend sources stay in the repository for clean upstream merges, but are never installed by this fork.
- First standalone release version: **`0.2.0`**; future release tag: `v0.2.0`.
- Native installation prefix moves from `/usr/share/boxflat` to **`/usr/share/boxflat-qt`**.
- Distribution channels: **GitHub Releases** with a source tarball, the native `install.sh`, and a **Flatpak** bundle/manifest.
- `.deb` packaging is explicitly out of scope.

## 1. Qt-only runtime and paths

- Replace hard-coded `/usr/share/boxflat` and `/app/share/boxflat` paths with `/usr/share/boxflat-qt` and `/app/share/boxflat-qt`.
- Make Qt the default and only installed UI. The Qt startup path must not import GTK, PyGObject, or `trayer`.
- Install only `boxflat-qt`: launcher, desktop entry, blue icon, AppStream metadata, backend, data/presets, udev rule, license/readme.
- `install.sh` installs Qt-only by default. GTK artifacts are never part of the native or Flatpak installation.
- Keep the native config directory at `~/.config/boxflat` so existing presets survive the path migration.
- Do not remove files belonging to a separate upstream GTK installation during install or uninstall.

## 2. Version and metadata

- Keep the fork version in one place as **`0.2.0`**, separate from the upstream core version (`v1.37.2`).
- Display both in the UI, e.g. `v0.2.0 · upstream v1.37.2`.
- Add `io.github.sexol123.boxflat-qt.metainfo.xml` with the fork's ID, name, description, links, Qt screenshots, release notes for `0.2.0`, and a launchable matching `io.github.sexol123.boxflat-qt.desktop`.
- Validate AppStream metadata and keep IDs consistent across the desktop file, metainfo, Flatpak manifest, and Qt application.

## 3. Flatpak

- Add `flatpak/io.github.sexol123.boxflat-qt.yml`:
  - `org.kde.Platform` / `org.kde.Sdk` 6.11;
  - `com.riverbankcomputing.PyQt.BaseApp` 6.11 so PyQt6 matches the KDE runtime Qt and keeps KDE/Breeze integration (BaseApp 6.12 is not published yet; keep manifest and workflows on 6.11 until available);
  - Python dependencies `pyserial`, `PyYAML`, `evdev`, `psutil`;
  - data path `/app/share/boxflat-qt/data`.
- Audit and minimally configure sandbox permissions: Moza serial/uinput devices, tray and notifications via D-Bus, host process listing for automatic presets, portals for file selection/autostart.
- Use the XDG Background portal for Flatpak autostart in the Qt UI instead of the GTK `Xdp` bindings.
- Document the manual host udev rule required for Flatpak, like upstream Flatpak.
- Build a `.flatpak` bundle for GitHub Releases. Keep the manifest suitable for a future Flathub submission, but do not submit it automatically.
- Verify on KDE Plasma: Wayland icon, tray, Breeze Light/Dark, real hardware, preset import, and autostart.

## 4. Source tarball, installer, and CI

- Build a reproducible `boxflat-qt-0.2.0.tar.gz` containing `install.sh`, the Flatpak manifest, data, and license (excluding upstream GTK `screens/`, which stay in git for clean merges); publish SHA-256 checksums.
- Give `install.sh` a clean staging mode without root or host udev reloads.
- GitHub Actions:
  - run `python3 tools/check_project.py`;
  - validate AppStream metadata;
  - verify Qt-only installer staging contents;
  - build the Flatpak bundle;
  - generate checksums;
  - attach the source tarball, `.flatpak`, and checksums to a GitHub Release for `v*` tags.
- Do not create or publish the release tag without explicit approval.

## 5. README and documentation

Rewrite `README.md` as the main page of the standalone **Boxflat-Qt** project:

- description of the Qt6/KDE fork and its relation to upstream;
- features and screenshots;
- native installation through `install.sh` into `/usr/share/boxflat-qt`;
- Flatpak installation and removal;
- running from source, dependencies, and testing;
- Flatpak udev rule;
- migration notes and preserving `~/.config/boxflat`;
- troubleshooting, GPL-3.0-only license, and upstream credits;
- Flatpak and release build process.

Keep `README-QT.md` as a detailed development/packaging guide, or fold it into the main README. Update `AGENTS.md`, the project skill, and `tools/check_project.py` for the new paths, version, and Flatpak workflow.

## 6. Verification

- Qt startup never imports GTK/PyGObject.
- `install.sh` stages only Qt files in `/usr/share/boxflat-qt`, without `__pycache__` or GTK artifacts.
- Version `0.2.0` is synchronized across code, AppStream metadata, and documentation.
- AppStream metadata validates.
- The Flatpak manifest is valid and CI builds a bundle with a headless import smoke test.
- Mandatory gate: `python3 tools/check_project.py` exits with code 0.

## 7. Ongoing upstream sync and fork-extension policy

The repeatable flow for always updating upstream while keeping only the Qt payload, and the rules for fork-specific edits without merge conflicts, are defined in `docs/upstream-sync.md` and enforced by:

- `tools/upstream_baseline.json` — recorded upstream commit/version/date of the last sync;
- `tools/upstream_policy.py` — path ownership categories (`fork-owned`, `integration-seam`, `shared-patch`, `fork-replaced`) with reasons and required regression tests;
- `tools/upstream_sync.py` — fetch/report/merge/record-baseline tool flagging overlaps, new upstream files, and unclassified fork edits;
- `tools/check_project.py` and `tests/test_upstream_policy.py` / `tests/test_upstream_sync.py` — gate and regression coverage for the sync workflow, baseline consistency, and Qt-only pruning boundaries.
