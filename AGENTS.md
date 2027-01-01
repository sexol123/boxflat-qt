# Boxflat Qt/KDE Fork — Agent Rules

1. **Follow the project workflow:** Before modifying architecture, versions, URLs, scripts, packaging, or releasing, consult `.agents/skills/qboxflat-workflow/SKILL.md`.
2. **Qt-only distribution:**
   - qBoxflat is the standalone Qt6/KDE Plasma frontend. Qt is the default and only shipped UI; GTK source files remain in the repository only for clean upstream merges and are never installed by `install.sh`.
   - Fork release version has one canonical source: `FORK_VERSION` in `boxflat/ui_qt/branding.py`. The upstream core version remains separate in `data/version`.
   - Native installation lives under `/usr/share/qboxflat` (Flatpak: `/app/share/qboxflat`). Native config path stays `~/.config/boxflat` to preserve presets.
   - Qt startup must never import `gi`, PyGObject, `cairo`, `trayer`, or GTK.
3. **Simplest, fastest, most reliable path:**
   - Reuse 100% of Boxflat's pure-Python core backend (`boxflat/*.py` except `app.py`) and the 14 existing panels (`boxflat/panels/*.py`) via the Qt6/KDE UI layer (`boxflat/ui_qt/`).
   - Prefer native KDE Plasma 6 integration via system Qt6 Widgets (`QPalette`, Breeze `QStyle`, `QIcon.fromTheme`, `QSystemTrayIcon`, `setDesktopFileName`), and use XDG portals for Flatpak file dialogs/autostart.
4. **Keep upstream merges clean and follow the upstream-sync workflow (`docs/upstream-sync.md`):**
   - Do not add GTK/Qt imports to core backend modules or to the pure device panels; new backend/panel modules are discovered automatically by `tools/check_project.py`.
   - Keep `upstream` pointing to `https://github.com/Lawstorant/boxflat.git` and avoid unnecessary churn in untouched upstream files.
   - Every path that differs from the recorded upstream baseline (`tools/upstream_baseline.json`) MUST be classified in `tools/upstream_policy.py` as `fork-owned`, `integration-seam`, `shared-patch`, or `fork-replaced`, with a reason and regression tests where required. Prefer isolated `boxflat/ui_qt/` modules; use narrow guarded seams in upstream panels only when unavoidable.
   - Sync upstream only through the documented workflow: `python3 tools/upstream_sync.py` (report), `--merge` (clean merge records the new baseline), resolve conflicts per policy category, then update policy/docs/tests. Never commit a merge with a stale baseline or unclassified change.
   - Keep the installed/packaged payload Qt-only: GTK sources stay in git for merges, but `install.sh` must never install them, and Qt startup must never import them.
5. **Tests are mandatory for our code:**
   - Every new module/helper/widget/installer/Flatpak behavior we write MUST come with automated tests under `tests/` that run headlessly (`QT_QPA_PLATFORM=offscreen`) without Moza hardware.
   - Keep Flatpak manifest, CI/release workflows, and `io.github.sexol123.qBoxflat.metainfo.xml` consistent (`org.kde.Platform`/`BaseApp` 6.11).
6. **Mandatory verification gate:**
   - Run `python3 tools/upstream_sync.py --no-fetch` and confirm the sync report is clean (`unclassified=0`, no policy violations).
   - Run `python3 tools/check_project.py` and confirm exit code `0` before finishing any task or preparing a commit.
   - Validate AppStream metadata with `appstreamcli validate --no-net io.github.sexol123.qBoxflat.metainfo.xml`.
   - **Review documentation manually** (`README.md`, `README-QT.md`, `CONTRIBUTING.md`, and AppStream release notes) for accuracy and logical consistency whenever user-facing behavior, packaging, workflows, or versions change — automated checks alone do not catch stale prose.
   - Do not create release tags or publish GitHub Releases without explicit confirmation.
7. **Git Flow & lightweight branching (solo-dev friendly):**
   - `main` holds stable releases (`v*` tags); `dev` is the integration branch.
   - Before editing code for a new feature or bugfix, if the current branch is `main` or `dev`, automatically create/switch to a `feat/<topic>` or `fix/<topic>` branch from `dev` (or `hotfix/<version>` from `main` for urgent stable fixes) — never commit new features directly to `main`.
   - Do not bump `FORK_VERSION` during `feat/*`/`fix/*` work; only bump versions via `python3 tools/bump_release.py` on `release/*` or `hotfix/*` branches before merging into `main` and tagging `v{FORK_VERSION}` (then merge back into `dev`).
