# Boxflat Qt/KDE Fork — Agent Rules

1. **Follow the project workflow:** Before modifying architecture, versions, URLs, scripts, packaging, or releasing, consult `.agents/skills/boxflat-qt-workflow/SKILL.md`.
2. **Qt-only distribution:**
   - Boxflat-Qt is the standalone Qt6/KDE Plasma frontend. Qt is the default and only shipped UI; GTK source files remain in the repository only for clean upstream merges and are never installed by `install.sh`.
   - Fork release version is `0.2.0` (`boxflat/ui_qt/branding.py`); upstream core version remains `data/version` (`v1.37.2`).
   - Native installation lives under `/usr/share/boxflat-qt` (Flatpak: `/app/share/boxflat-qt`). Native config path stays `~/.config/boxflat` to preserve presets.
   - Qt startup must never import `gi`, PyGObject, `cairo`, `trayer`, or GTK.
3. **Simplest, fastest, most reliable path:**
   - Reuse 100% of Boxflat's pure-Python core backend (`boxflat/*.py` except `app.py`) and the 14 existing panels (`boxflat/panels/*.py`) via the Qt6/KDE UI layer (`boxflat/ui_qt/`).
   - Prefer native KDE Plasma 6 integration via system Qt6 Widgets (`QPalette`, Breeze `QStyle`, `QIcon.fromTheme`, `QSystemTrayIcon`, `setDesktopFileName`), and use XDG portals for Flatpak file dialogs/autostart.
4. **Keep upstream merges clean:**
   - Do not add GTK/Qt imports to core backend modules or to the 10 pure device panels.
   - Keep `upstream` pointing to `https://github.com/Lawstorant/boxflat.git` and avoid unnecessary churn in untouched upstream files.
5. **Tests are mandatory for our code:**
   - Every new module/helper/widget/installer/Flatpak behavior we write MUST come with automated tests under `tests/` that run headlessly (`QT_QPA_PLATFORM=offscreen`) without Moza hardware.
   - Keep Flatpak manifest, CI/release workflows, and `io.github.sexol123.boxflat-qt.metainfo.xml` consistent (`org.kde.Platform`/`BaseApp` 6.11).
6. **Mandatory verification gate:**
   - Run `python3 tools/check_project.py` and confirm exit code `0` before finishing any task or preparing a commit.
   - Validate AppStream metadata with `appstreamcli validate --no-net io.github.sexol123.boxflat-qt.metainfo.xml`.
   - Do not create release tags or publish GitHub Releases without explicit confirmation.
