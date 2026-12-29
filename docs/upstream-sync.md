# Upstream synchronization and fork-extension policy

qBoxflat regularly merges upstream Boxflat (`https://github.com/Lawstorant/boxflat.git`)
while shipping **only** the Qt6/KDE frontend and its required Python backend. This
document defines the repeatable sync workflow, what is kept versus pruned, and how
to add fork-specific code without creating merge conflicts or regressions.

This document is normative: `tools/upstream_policy.py`,
`tools/upstream_baseline.json`, `tools/upstream_sync.py`, `tools/check_project.py`,
`AGENTS.md`, `.agents/skills/qboxflat-workflow/SKILL.md`, and the tests enforce it.

## 1. Core principles

1. **Keep upstream sources mergeable, ship Qt-only.**
   - Upstream GTK files (`boxflat/app.py`, `boxflat/widgets/*.py`, upstream desktop
     entry/metainfo/icon/screens, `boxflat.sh`, `data/style.css`,
     `data/autostart.desktop`) stay in the git tree for clean upstream merges.
   - The installer is the pruning boundary: `install.sh` copies only the Qt payload
     (`entrypoint.py`, `boxflat/` without GTK app/widgets, `boxflat/ui_qt/`,
     selected `data/` files, Qt icon/desktop/metainfo, udev rules, docs) and deletes
     `boxflat/app.py`, GTK widget modules, `__pycache__`, and `*.pyc`/`*.pyo` from
     the staged tree. The Flatpak build uses the same staging mode.
   - "Remove everything unnecessary" means removing it from the **installed and
     packaged payload and from runtime imports**, not deleting upstream source files
     from git (deleting them would only create conflicts on every future merge).
2. **Never edit an upstream-owned file without declaring it.**
   - Every path that differs from the recorded upstream baseline must have an entry
     in `tools/upstream_policy.py` with a category, a reason, and regression tests
     where required.
   - `tools/check_project.py` fails on any unclassified tracked/staged change since
     the baseline and on missing referenced tests. New files must be staged (`git add`)
     before running the pre-commit gate; CI checks the whole committed tree.
3. **Prefer isolated Qt modules, then narrow seams, then shared patches.**
   - New functionality belongs in `boxflat/ui_qt/` or a new fork-owned module.
   - Only touch a shared upstream file when wiring is unavoidable, and keep the fork
     change as small and clearly delimited as possible.
4. **Verify every sync and every shared edit.**
   - Run `python3 tools/upstream_sync.py --no-fetch`, `python3 tools/check_project.py`,
     and `appstreamcli validate --no-net io.github.sexol123.qBoxflat.metainfo.xml`.
   - The unit suite checks Qt-only staging, GTK-free Qt startup, all panels, version
     and metadata consistency, and the upstream-sync tooling itself.

## 2. Upstream baseline and ownership categories

`tools/upstream_baseline.json` records the upstream commit/version of the last
completed sync:

```json
{
  "upstream_commit": "<40-char git SHA from upstream/main>",
  "upstream_version": "v1.37.2",
  "synced_at": "YYYY-MM-DD"
}
```

`tools/upstream_policy.py` is the single source of truth for fork/upstream file
ownership. Every fork-modified path must match one of these categories:

| Category | Meaning | Conflict rule |
|----------|---------|---------------|
| `fork-owned` | New fork files/directories (`boxflat/ui_qt/`, `tests/`, `tools/`, `flatpak/`, `docs/`, `icons-qt/`, `screens-qt/`, packaging/metadata, `boxflat/curve.py`, etc.) | Keep the fork implementation; adopt upstream changes only intentionally. |
| `integration-seam` | Small guarded fork block inside an upstream file (`entrypoint.py`, `boxflat/widgets/__init__.py`, `boxflat/panels/settings_panel.py`, `home.py`, `others.py`, `presets.py`) | Start from upstream, reapply the Qt seam, run the listed regression tests. |
| `shared-patch` | Intentional functional change to shared backend/panel/rule code (`boxflat/panels/handbrake.py`, `pedals.py`, `boxflat/preset_handler.py`, `boxflat/process_handler.py`, `boxflat/serial_handler.py`, `udev/99-boxflat.rules`) | Merge upstream logic with the fork behavior; preserve documented behavior and run tests. |
| `fork-replaced` | Upstream file wholly superseded by fork version (`README.md`, `install.sh`) | Keep fork version (`git checkout --ours` during conflict), manually port relevant upstream fixes/notes. |
| *(unlisted)* | Upstream-owned file: must not be edited by the fork | Accept upstream (`git checkout --theirs -- <path>`) and implement Qt behavior in `boxflat/ui_qt/` or via a newly declared seam. |

Categories requiring regression tests: `integration-seam`, `shared-patch`,
`fork-replaced`. Every listed path must exist; the baseline `upstream_version`
must match `data/version`.

## 3. Adding fork-specific functionality safely

Decision order when implementing a fork feature or fix:

1. **Put it in fork-owned code.**
   - UI behavior: new module/helper in `boxflat/ui_qt/`.
   - Reusable backend logic: a new fork-owned module (for example `boxflat/curve.py`)
     instead of modifying an upstream core module.
   - Packaging/docs/tests: fork-owned files (`install.sh`, `flatpak/`, `docs/`,
     `tests/`, `tools/`).
2. **Wire through the existing Qt seam.**
   - Shared panels import widgets through `boxflat/widgets/__init__.py`, which routes
     to `boxflat/ui_qt/widgets.py` when `BOXFLAT_UI=qt`. Add missing widget classes
     there instead of changing upstream panel widget imports.
   - Shared panels inherit `SettingsPanel`; the Qt base override lives in
     `boxflat/ui_qt/settings_panel.py` and is selected in
     `boxflat/panels/settings_panel.py`.
   - Qt startup sets `BOXFLAT_UI=qt` before importing panels; never add GTK/Qt
     imports to core backend modules or the pure device panels.
3. **Add a narrow seam in an upstream panel only if unavoidable.**
   - Guard fork-only branches with `if os.environ.get("BOXFLAT_UI") == "qt":` (or
     keep the upstream GTK branch unchanged while adding a Qt branch).
   - Keep the diff minimal and local; do not reformat surrounding upstream code.
   - Register the path in `tools/upstream_policy.py` with category
     `integration-seam`, a concrete reason, and at least one regression test file
     under `tests/`. Add/extend tests that exercise the Qt branch and, where
     applicable, assert GTK behavior is unchanged.
4. **If shared backend correctness is required by both UIs, use a shared patch.**
   - Keep the change small, documented, and covered by tests; register as
     `shared-patch` with tests.
   - Example: `CurveGuard` protects pedal/handbrake curves during normal operation
     and preset import/export, so `handbrake.py`, `pedals.py`, and
     `preset_handler.py` are registered shared patches.
5. **If an upstream file is wholly superseded (README/installer), register it as
   `fork-replaced` and port upstream changes manually.**
6. **After any fork change:**
   - Run `python3 tools/upstream_sync.py --no-fetch` and confirm
     `unclassified=0` and `Upstream policy: all fork edits are classified.`
   - Run `python3 tools/check_project.py` and `appstreamcli validate --no-net
     io.github.sexol123.qBoxflat.metainfo.xml`.
   - Update documentation/version inventories if scripts, URLs, versions, or
     packaging behavior changed.

### 3.1 Upstream additions checklist

When upstream adds or changes files during a sync, review and handle:

- **New panel/module/backend file**: check architecture purity (automatic discovery
  in `tools/check_project.py` covers new `boxflat/*.py` and `boxflat/panels/*.py`,
  except the UI-coupled panel list); add any required Qt widget shims to
  `boxflat/ui_qt/widgets.py`; wire the panel into `boxflat/ui_qt/app.py` if it
  should appear in the Qt UI; update the all-panels Qt test.
- **New data file required at runtime**: copy it in `install.sh` (explicit data file
  list or `data/presets` directory) and cover it in the staged-install test.
- **New Python dependency**: update `requirements-qt.txt` and, if needed,
  `flatpak/python3-requirements.yaml` with pinned URL/SHA-256, and update docs/CI.
- **New upstream widget class**: export it from `boxflat/widgets/__init__.py` and
  implement/export the Qt equivalent in `boxflat/ui_qt/widgets.py`; extend widget and
  panel demo tests.
- **Changed `data/version` / upstream metainfo**: keep upstream `data/version` and
  source-only upstream metadata in sync with upstream; do not overwrite the fork
  version (`FORK_VERSION` in `boxflat/ui_qt/branding.py`) or Qt metadata. Update the
  documented upstream version inventory (`SKILL.md`, `README-QT.md`) when it changes.
- **New upstream remote/URL behavior**: run the URL audit via the gate; keep URLs
  HTTPS and preserve upstream-owned files unless a policy entry is added.

## 4. Periodic upstream sync runbook

Prerequisites: a clean working tree on the fork branch (for example
`release/qt-only-distribution`), and the `upstream` remote configured:

```bash
git remote -v
# upstream must point at https://github.com/Lawstorant/boxflat.git
# if missing:
git remote add upstream https://github.com/Lawstorant/boxflat.git
```

### Step 1 — Plan sync and report overlaps

```bash
python3 tools/upstream_sync.py
```

This fetches `upstream` (`--tags --prune`) and prints:

- the recorded baseline vs `upstream/main` (commit, version, commits ahead/behind);
- fork changes since baseline by policy category and any unclassified violations;
- **overlap review**: files changed by both upstream and the fork, with each path's
  category, conflict hint, and regression tests;
- **new upstream files** to review for Qt wiring, shims, or pruning.

Use `--no-fetch` to inspect local refs offline; use `--upstream-ref <ref>` for a
specific upstream ref.

If the report shows **upstream policy violations**, fix them first (classify the path
in `tools/upstream_policy.py` with reason/tests, or revert the fork edit/commit to an
upstream-owned file). The merge tool refuses to proceed otherwise.

### Step 2 — Merge upstream

For a clean merge that also records the new baseline in the merge commit:

```bash
python3 tools/upstream_sync.py --merge
```

The tool checks for a clean tree, merges with `--no-commit --no-ff`, updates
`tools/upstream_baseline.json`, stages it, and commits the merge. If upstream is
already current it leaves the tree untouched.

If the merge reports conflicts (exit code 1), resolve them using the overlap hints
and the category rules in section 2, then:

```bash
git status
# edit conflicted files; resolve each according to its category
git diff --name-only --diff-filter=U
git add <resolved-files> ... tools/upstream_baseline.json
python3 tools/upstream_sync.py --record-baseline --no-fetch
git add tools/upstream_baseline.json
git commit --no-edit
```

`--record-baseline` verifies that `upstream/main` is actually merged (or is the
pending merge) before writing the baseline. Never commit the merge with a stale
baseline: after the sync, `git diff baseline..HEAD` must show only fork changes.

### Step 3 — Review upstream deltas and Qt-only boundaries

Use the report from step 1 plus:

```bash
git log --oneline <old-baseline>..<new-baseline>
git diff --stat <old-baseline>..<new-baseline>
```

Then:

1. Apply the upstream-additions checklist in section 3.1.
2. Port upstream fixes into fork-owned/replaced/shared-patch files only where
   applicable; do not let mechanical upstream changes overwrite Qt seams or the
   `CurveGuard` behavior.
3. Confirm source-only/GTK-only files stay out of the installed payload (the
   staged-install tests enforce this):
   - `boxflat/app.py`, `boxflat/widgets/*.py` (except `__init__.py`),
   - upstream GTK desktop entry/metainfo/icon, `boxflat.sh`, `screens/`,
     `screens-qt/`, `data/style.css`, `data/autostart.desktop`, `__pycache__`, `*.pyc`.
   - `tools/build_source_archive.py` also excludes upstream GTK `screens/` from the
     release source archive while keeping it in git for clean merges.
4. If upstream introduced a new seam or fork-owned path, update
   `tools/upstream_policy.py` and its tests/docs together.

### Step 4 — Mandatory verification after every sync

```bash
python3 tools/upstream_sync.py --no-fetch
python3 tools/check_project.py
appstreamcli validate --no-net io.github.sexol123.qBoxflat.metainfo.xml
```

Expected: report says upstream is synchronized, `unclassified=0`; gate exits 0; AppStream
validation passes. The gate runs the whole headless test suite, including Qt-only
installer staging, GTK-free Qt startup, all-panel demo/startup, policy tests, and
upstream-sync tool tests.

Optional manual Qt-only staging smoke check:

```bash
stage="$(mktemp -d)"
./install.sh add-prefix "$stage" no-udev
test ! -e "$stage/usr/share/qboxflat/boxflat/app.py"
test -z "$(find "$stage/usr/share/qboxflat/boxflat/widgets" -name '*.py' ! -name '__init__.py')"
test -z "$(find "$stage/usr/share/qboxflat" \( -name '__pycache__' -o -name '*.pyc' \))"
```

For release preparation, also complete the real KDE Plasma/Flatpak hardware checks
listed in `README-QT.md` (tray/Wayland icon, Breeze themes, Moza hardware, preset
import, autostart, udev detection).

### Step 5 — Commit and document

- Commit the merge (already done by `--merge` on clean merges) and any follow-up Qt
  wiring/pruning/doc changes separately.
- Update the version inventory in `.agents/skills/qboxflat-workflow/SKILL.md` and
  `README-QT.md` if `data/version` or `FORK_VERSION` changed.
- Re-run both mandatory commands before finishing. Do not push tags or publish
  GitHub Releases without explicit approval.

## 5. Conflict resolution cheat sheet

During `git merge`, `--ours` is the current fork branch and `--theirs` is upstream.

| Path category | Typical conflict resolution |
|---------------|-----------------------------|
| unlisted upstream-owned | `git checkout --theirs -- <path>`; implement Qt behavior in `boxflat/ui_qt/` or a new policy-declared seam. |
| `fork-owned` | Keep ours; manually fold in upstream changes only if they apply to the fork design. |
| `integration-seam` | Start from upstream's new logic, re-apply the minimal Qt seam, then run the policy entry's tests. |
| `shared-patch` | Combine upstream logic with the documented fork patch (for example `CurveGuard` clamping); run listed tests. |
| `fork-replaced` | Keep ours (`git checkout --ours -- <path>`), then manually port applicable upstream text/installer fixes. |

After editing any conflicted file, verify with the mandatory gate and update the
policy entry/tests if the seam or behavior changed.

## 6. Tooling reference

- `tools/upstream_baseline.json` — last synced upstream commit/version/date.
- `tools/upstream_policy.py` — categories, path ownership, reasons, and required tests.
- `tools/upstream_sync.py` — `fetch/report` (default), `--merge`, `--record-baseline`,
  `--no-fetch`, `--upstream-ref`, `--repo`. Exit code 1 on conflicts, policy
  violations, or sync errors.
- `tools/check_project.py` — mandatory gate; includes upstream policy checks
  (`policy_errors` + tracked/staged changes since baseline must all be classified) and
  dynamic architecture purity discovery for new upstream backend/panel files.
- `tools/build_source_archive.py` — deterministic source tarball; keeps the sources
  required by the gate but omits upstream GTK `screens/` from the release archive.
- `tests/test_upstream_policy.py`, `tests/test_upstream_sync.py` — policy validation,
  baseline errors, classification precedence, report formatting, and git merge/baseline
  behavior in temporary repositories.
- CI (`/.github/workflows/ci.yml`) checks out full history (`fetch-depth: 0`) so the
  policy diff against the baseline is enforced on pushes and pull requests.
