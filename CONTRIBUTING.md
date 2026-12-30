# Contributing to qBoxflat

Thank you for helping improve **qBoxflat**!

## Branching & Pull Requests (Git Flow)

- Open all pull requests against **`dev`** (never directly against `main`, which holds stable releases only).
- Use descriptive branch names such as `feat/<topic>`, `fix/<topic>`, or `docs/<topic>`.
- Do **not** bump `FORK_VERSION` in feature or bugfix PRs; version bumps happen only on `release/*` or `hotfix/*` branches via `tools/bump_release.py`.

## Architecture & Upstream Compatibility

- Put Qt6 / KDE Plasma UI changes in `boxflat/ui_qt/`.
- Keep Qt startup completely free of GTK bindings (`gi`, PyGObject, `cairo`, `trayer`).
- Keep core backend modules (`boxflat/*.py` except `app.py`) and pure device panels (`boxflat/panels/*.py`) free of direct PyQt6/GTK imports so `git merge upstream/main` stays clean.
- Every path that differs from the recorded upstream baseline (`tools/upstream_baseline.json`) must be classified in `tools/upstream_policy.py` (`fork-owned`, `integration-seam`, `shared-patch`, or `fork-replaced`), with regression tests where required. See [`docs/upstream-sync.md`](./docs/upstream-sync.md).

## Verification Before Submitting

Run all checks headlessly (no Moza hardware or display server required):

```bash
python3 tools/upstream_sync.py --no-fetch
QT_QPA_PLATFORM=offscreen python3 tools/check_project.py
appstreamcli validate --no-net io.github.sexol123.qBoxflat.metainfo.xml
```

- `upstream_sync.py --no-fetch` must report `unclassified=0`.
- `tools/check_project.py` must exit with `0`.
- New behavior, helpers, widgets, or packaging fixes should include headless tests under `tests/`.

## Translations & Presets

- Locale files live in `data/i18n/*.yml`. All 54 translation files must share the exact same set of non-empty keys (enforced by `tests/test_qt_i18n.py`).
- Bundled presets live in `data/presets/`. MOZA Pit House `.mzpreset` / `preset.json` files can be converted using `tools/convert_pithouse_presets.py`.

## Bug Reports & Feature Requests

Report issues at <https://github.com/sexol123/qBoxflat/issues>. When reporting a bug, include:

- installation format (`native` DEB/RPM/AUR/`install.sh`, `snap edition`, or `flatpak edition`);
- Linux distribution, desktop environment, and kernel version;
- connected Moza device model(s).

## License

By contributing, you agree that your contributions are licensed under the **GNU General Public License v3.0 only** (`GPL-3.0-only`). See [`LICENSE`](./LICENSE).
