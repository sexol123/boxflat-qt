#!/usr/bin/env python3
"""Fetch, inspect, merge and record upstream Boxflat synchronization.

qBoxflat keeps upstream sources in the repository so `upstream/main` merges
stay clean, while all *shipped* artifacts are Qt-only. This tool reports which
upstream changes overlap fork-modified files, flags unclassified fork edits,
and can merge upstream while recording the new baseline commit/version.

See docs/upstream-sync.md for the full workflow.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.upstream_policy import (  # noqa: E402
    CATEGORIES,
    CATEGORY_FORK_OWNED,
    CATEGORY_FORK_REPLACED,
    CATEGORY_INTEGRATION_SEAM,
    CATEGORY_SHARED_PATCH,
    UPSTREAM_REF,
    PolicyEntry,
    classify_path,
    load_baseline,
    write_baseline,
)

UPSTREAM_OWNED_LABEL = "upstream-owned"
UPSTREAM_OWNED_NOTE = "Upstream-owned file: do not edit in the fork."


class GitError(RuntimeError):
    """Raised when a required git operation fails."""


@dataclass(frozen=True)
class PathChange:
    path: str
    status: str
    category: str | None
    reason: str = ""
    tests: tuple[str, ...] = ()

    @property
    def is_upstream_owned(self) -> bool:
        return self.category is None


@dataclass(frozen=True)
class Overlap:
    path: str
    category: str | None
    reason: str
    tests: tuple[str, ...]
    upstream_status: str
    fork_status: str


@dataclass(frozen=True)
class SyncAnalysis:
    branch: str
    head: str
    upstream_ref: str
    upstream_commit: str
    upstream_version: str
    baseline_commit: str
    baseline_version: str
    synced_at: str
    dirty: bool
    upstream_ahead: int
    upstream_diverged: int
    upstream_changes: tuple[PathChange, ...]
    fork_changes: tuple[PathChange, ...]
    overlaps: tuple[Overlap, ...]
    policy_violations: tuple[PathChange, ...]
    new_upstream_files: tuple[PathChange, ...]

    @property
    def up_to_date(self) -> bool:
        return self.upstream_ahead == 0 and self.upstream_diverged == 0


def run_git(
    root: Path,
    *args: str,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(
        ["git", "-c", "core.quotePath=false", *args],
        cwd=str(root),
        capture_output=True,
        text=True,
    )
    if check and proc.returncode != 0:
        stderr = proc.stderr.strip() or proc.stdout.strip()
        raise GitError(f"git {' '.join(args)} failed: {stderr}")
    return proc


def rev_parse(root: Path, ref: str) -> str:
    proc = run_git(root, "rev-parse", "--verify", f"{ref}^{{commit}}", check=False)
    if proc.returncode != 0:
        raise GitError(f"Unknown git revision: {ref}")
    return proc.stdout.strip()


def file_at_ref(root: Path, ref: str, relative_path: str) -> str:
    proc = run_git(root, "show", f"{ref}:{relative_path}", check=False)
    if proc.returncode != 0:
        return ""
    return proc.stdout.strip()


def _parse_name_status(output: str) -> list[tuple[str, str]]:
    changes: list[tuple[str, str]] = []
    for line in output.splitlines():
        if not line.strip():
            continue
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        status, path = parts[0].strip(), parts[-1].strip()
        if path:
            changes.append((status[:1], path))
    return changes


def changed_paths(root: Path, base_ref: str, target_ref: str) -> list[tuple[str, str]]:
    """Return (status, path) tuples changed between two git refs."""
    proc = run_git(
        root,
        "diff",
        "--name-status",
        "--no-renames",
        f"{base_ref}..{target_ref}",
    )
    return _parse_name_status(proc.stdout)


def worktree_changes(root: Path, base_ref: str) -> list[tuple[str, str]]:
    """Return tracked/staged changes between baseline and the working tree.

    Untracked files are intentionally ignored so local scratch files cannot break
    the verification gate; stage new files before running the gate (CI checks the
    committed tree regardless).
    """
    proc = run_git(
        root,
        "diff",
        "--name-status",
        "--no-renames",
        base_ref,
    )
    return _parse_name_status(proc.stdout)


def check_baseline_diff(root: Path = ROOT) -> list[str]:
    """Return upstream-policy violations in the working tree vs baseline.

    This is used by ``tools/check_project.py``. It is a no-op outside a git
    checkout (for example when running tests from a source tarball) or when
    the baseline commit is not available in a shallow clone; baseline file
    validation itself is always performed by ``upstream_policy.baseline_errors``.
    """
    root = Path(root)
    probe = run_git(root, "rev-parse", "--git-dir", check=False)
    if probe.returncode != 0:
        return []
    try:
        baseline = load_baseline(root)
    except (OSError, ValueError):
        return []
    baseline_commit = str(baseline.get("upstream_commit", "")).strip()
    if not baseline_commit:
        return []
    exists = run_git(
        root, "rev-parse", "--verify", f"{baseline_commit}^{{commit}}", check=False
    )
    if exists.returncode != 0:
        return []

    errors: list[str] = []
    for status, path in worktree_changes(root, baseline_commit):
        if classify_path(path) is None:
            errors.append(
                f"Unclassified change since upstream baseline: {status} {path} "
                "(classify in tools/upstream_policy.py with reason and tests, or revert)"
            )
    return errors


def _path_change(status: str, path: str) -> PathChange:
    entry: PolicyEntry | None = classify_path(path)
    if entry is None:
        return PathChange(path=path, status=status, category=None)
    return PathChange(
        path=path,
        status=status,
        category=entry.category,
        reason=entry.reason,
        tests=entry.tests,
    )


def analyze_upstream_sync(
    root: Path = ROOT,
    upstream_ref: str = UPSTREAM_REF,
    head_ref: str = "HEAD",
) -> SyncAnalysis:
    """Analyze divergence between baseline, HEAD, and upstream."""
    root = Path(root)
    baseline = load_baseline(root)
    baseline_commit = str(baseline.get("upstream_commit", ""))
    baseline_version = str(baseline.get("upstream_version", ""))
    synced_at = str(baseline.get("synced_at", ""))

    head = rev_parse(root, head_ref)
    upstream_commit = rev_parse(root, upstream_ref)
    # Verify the recorded baseline commit is present in this clone/history.
    rev_parse(root, baseline_commit)

    upstream_version = file_at_ref(root, upstream_ref, "data/version")
    branch_proc = run_git(root, "rev-parse", "--abbrev-ref", "HEAD")
    branch = branch_proc.stdout.strip() or "HEAD"
    dirty = bool(run_git(root, "status", "--porcelain").stdout.strip())

    upstream_ahead = int(
        run_git(root, "rev-list", "--count", f"{baseline_commit}..{upstream_ref}").stdout.strip()
        or "0"
    )
    upstream_diverged = int(
        run_git(root, "rev-list", "--count", f"{upstream_ref}..{baseline_commit}").stdout.strip()
        or "0"
    )

    upstream_changes = tuple(
        _path_change(status, path)
        for status, path in changed_paths(root, baseline_commit, upstream_ref)
    )
    fork_changes = tuple(
        _path_change(status, path)
        for status, path in changed_paths(root, baseline_commit, head_ref)
    )

    upstream_by_path = {change.path: change for change in upstream_changes}
    fork_by_path = {change.path: change for change in fork_changes}

    overlaps: list[Overlap] = []
    for path in sorted(set(upstream_by_path) & set(fork_by_path)):
        fork_change = fork_by_path[path]
        upstream_change = upstream_by_path[path]
        overlaps.append(
            Overlap(
                path=path,
                category=fork_change.category,
                reason=fork_change.reason or UPSTREAM_OWNED_NOTE,
                tests=fork_change.tests,
                upstream_status=upstream_change.status,
                fork_status=fork_change.status,
            )
        )

    policy_violations = tuple(
        change for change in fork_changes if change.category is None
    )
    new_upstream_files = tuple(
        change for change in upstream_changes if change.status == "A"
    )

    return SyncAnalysis(
        branch=branch,
        head=head,
        upstream_ref=upstream_ref,
        upstream_commit=upstream_commit,
        upstream_version=upstream_version,
        baseline_commit=baseline_commit,
        baseline_version=baseline_version,
        synced_at=synced_at,
        dirty=dirty,
        upstream_ahead=upstream_ahead,
        upstream_diverged=upstream_diverged,
        upstream_changes=upstream_changes,
        fork_changes=fork_changes,
        overlaps=tuple(overlaps),
        policy_violations=policy_violations,
        new_upstream_files=new_upstream_files,
    )


def conflict_hint(category: str | None) -> str:
    if category == CATEGORY_FORK_OWNED:
        return (
            "Upstream touched a fork-owned path. Keep the fork implementation "
            "unless an upstream change is intentionally being adopted."
        )
    if category == CATEGORY_INTEGRATION_SEAM:
        return (
            "Keep the Qt integration seam and merge upstream changes around it; "
            "run the regression tests listed in tools/upstream_policy.py."
        )
    if category == CATEGORY_SHARED_PATCH:
        return (
            "Merge upstream logic with the fork's functional patch; preserve "
            "documented behavior and run the listed regression tests."
        )
    if category == CATEGORY_FORK_REPLACED:
        return (
            "Keep the fork version (`git checkout --ours -- <path>` during a "
            "conflict), then manually port applicable upstream changes."
        )
    return "Upstream-owned path: keep upstream (`git checkout --theirs -- <path>`) and do not add fork edits."


def format_report(analysis: SyncAnalysis) -> str:
    lines: list[str] = []
    lines.append("qBoxflat upstream sync report")
    lines.append(f"Branch: {analysis.branch} (working tree dirty: {'yes' if analysis.dirty else 'no'})")
    lines.append(
        f"Recorded baseline: {analysis.baseline_commit[:12]} "
        f"({analysis.baseline_version}, synced {analysis.synced_at})"
    )
    lines.append(
        f"Upstream {analysis.upstream_ref}: {analysis.upstream_commit[:12]} "
        f"({analysis.upstream_version or 'unknown version'})"
    )
    lines.append(
        f"Commits since baseline: upstream ahead={analysis.upstream_ahead}, "
        f"baseline not in upstream={analysis.upstream_diverged}"
    )
    if analysis.upstream_ahead == 0 and analysis.upstream_diverged == 0:
        lines.append("Upstream status: already synchronized with the recorded baseline.")

    counts = {category: 0 for category in CATEGORIES}
    unclassified = 0
    for change in analysis.fork_changes:
        if change.category is None:
            unclassified += 1
        else:
            counts[change.category] = counts.get(change.category, 0) + 1
    lines.append(
        "Fork changes since baseline: "
        f"{len(analysis.fork_changes)} total | "
        + ", ".join(f"{category}={counts.get(category, 0)}" for category in CATEGORIES)
        + f", unclassified={unclassified}"
    )

    upstream_counts: dict[str, int] = {}
    for change in analysis.upstream_changes:
        upstream_counts[change.status] = upstream_counts.get(change.status, 0) + 1
    status_summary = ", ".join(
        f"{status}={upstream_counts[status]}" for status in sorted(upstream_counts)
    )
    lines.append(
        f"Upstream changes since baseline: {len(analysis.upstream_changes)}"
        + (f" ({status_summary})" if status_summary else "")
    )

    if analysis.overlaps:
        lines.append("")
        lines.append("Overlap review (files changed by both upstream and the fork):")
        for overlap in analysis.overlaps:
            category = overlap.category or UPSTREAM_OWNED_LABEL
            lines.append(
                f"  - [{category}] {overlap.path} "
                f"(upstream {overlap.upstream_status}, fork {overlap.fork_status})"
            )
            lines.append(f"      reason: {overlap.reason}")
            lines.append(f"      hint: {conflict_hint(overlap.category)}")
            if overlap.tests:
                lines.append(f"      tests: {', '.join(overlap.tests)}")
    else:
        lines.append("Overlap review: no upstream/fork path overlap since baseline.")

    if analysis.new_upstream_files:
        lines.append("")
        lines.append("New upstream files to review for Qt wiring, shims or pruning:")
        for change in analysis.new_upstream_files:
            category = change.category or UPSTREAM_OWNED_LABEL
            lines.append(f"  - [{category}] {change.path}")

    if analysis.policy_violations:
        lines.append("")
        lines.append("UPSTREAM POLICY VIOLATIONS (unclassified fork edits):")
        for change in analysis.policy_violations:
            lines.append(f"  - {change.status} {change.path}")
        lines.append(
            "  Add each path to tools/upstream_policy.py with a reason and regression "
            "tests, or revert the fork edit."
        )
    else:
        lines.append("Upstream policy: all fork edits are classified.")

    lines.append("")
    lines.append("Recommended next steps:")
    step = 1
    if analysis.policy_violations:
        lines.append(
            f"  {step}. Fix the unclassified fork changes above (classify each path in "
            "tools/upstream_policy.py with reason and tests, or revert it)."
        )
        step += 1
    elif analysis.up_to_date:
        lines.append(
            f"  {step}. Upstream is already synchronized; no merge is needed."
        )
        step += 1
    else:
        lines.append(
            f"  {step}. Run `python3 tools/upstream_sync.py --merge` to fetch, merge "
            "and record the new baseline."
        )
        step += 1
        lines.append(
            f"  {step}. If conflicts occur, resolve them with the hints above, run "
            "`git add <files>` and `python3 tools/upstream_sync.py --record-baseline "
            "--no-fetch`, then commit the merge."
        )
        step += 1
    lines.append(f"  {step}. Run the mandatory gate and validate AppStream metadata:")
    step += 1
    lines.append("       python3 tools/check_project.py")
    lines.append(
        "       appstreamcli validate --no-net io.github.sexol123.qBoxflat.metainfo.xml"
    )
    lines.append(
        f"  {step}. Review new upstream files/shims/pruning, update docs/versions/policy "
        "if needed, and commit follow-up fixes."
    )
    return "\n".join(lines)


def fetch_upstream(root: Path = ROOT) -> None:
    proc = run_git(root, "remote", "get-url", "upstream", check=False)
    if proc.returncode != 0:
        raise GitError(
            "Git remote 'upstream' is not configured; add it with "
            "git remote add upstream https://github.com/Lawstorant/boxflat.git"
        )
    run_git(root, "fetch", "upstream", "--tags", "--prune")


def _merge_in_progress(root: Path) -> bool:
    proc = run_git(root, "rev-parse", "--verify", "-q", "MERGE_HEAD", check=False)
    return proc.returncode == 0


def ensure_upstream_merged(
    root: Path,
    upstream_ref: str = UPSTREAM_REF,
) -> str:
    """Verify upstream_ref is merged (or is the pending merge) and return its commit."""
    upstream_commit = rev_parse(root, upstream_ref)
    ancestor = run_git(
        root, "merge-base", "--is-ancestor", upstream_commit, "HEAD", check=False
    )
    if ancestor.returncode == 0:
        return upstream_commit
    if _merge_in_progress(root):
        merge_head = rev_parse(root, "MERGE_HEAD")
        if merge_head == upstream_commit:
            return upstream_commit
    raise RuntimeError(
        f"Upstream revision {upstream_ref} ({upstream_commit[:12]}) is not merged into HEAD; "
        "finish the merge before recording the baseline."
    )


def record_baseline(
    root: Path = ROOT,
    upstream_ref: str = UPSTREAM_REF,
    synced_at: str | None = None,
) -> dict[str, str]:
    """Record the merged upstream commit/version as the new baseline."""
    root = Path(root)
    upstream_commit = ensure_upstream_merged(root, upstream_ref)
    version = file_at_ref(root, upstream_ref, "data/version")
    if not version:
        version = (root / "data" / "version").read_text(encoding="utf-8").strip()
    return write_baseline(root, upstream_commit, version, synced_at)


def merge_upstream(
    root: Path = ROOT,
    upstream_ref: str = UPSTREAM_REF,
    fetch: bool = True,
    commit: bool = True,
    output=None,
) -> int:
    """Fetch and merge upstream, preserving conflict state for manual resolution.

    On a clean merge the upstream baseline file is updated in the same commit.
    If conflicts occur the merge is left in progress; resolve conflicts, run
    ``--record-baseline --no-fetch``, then commit.

    Returns process exit code (0 on success/up-to-date, 1 on conflict/error).
    """
    out = output or print
    root = Path(root)
    if fetch:
        fetch_upstream(root)

    if run_git(root, "status", "--porcelain").stdout.strip():
        out("Working tree is not clean; commit or stash changes before syncing upstream.")
        return 1

    analysis = analyze_upstream_sync(root, upstream_ref=upstream_ref)
    out(format_report(analysis))
    if analysis.policy_violations:
        out("Refusing to merge while fork edits violate tools/upstream_policy.py.")
        return 1
    if analysis.up_to_date:
        out(
            f"Baseline already current: {analysis.baseline_commit[:12]} "
            f"({analysis.baseline_version})"
        )
        return 0

    merge_proc = run_git(
        root, "merge", "--no-commit", "--no-ff", upstream_ref, check=False
    )
    if merge_proc.stdout.strip():
        out(merge_proc.stdout.strip())
    if merge_proc.stderr.strip():
        out(merge_proc.stderr.strip())

    if merge_proc.returncode != 0:
        out("")
        out("Merge has conflicts. Resolve them using the overlap hints above:")
        out("  - run `git status` and `git diff --name-only --diff-filter=U`")
        out("  - edit conflicted files according to their policy category")
        out("  - `git add <resolved files>`")
        out("  - `python3 tools/upstream_sync.py --record-baseline --no-fetch`")
        out("  - `git add tools/upstream_baseline.json` and commit the merge")
        out("  - run the mandatory gate after committing")
        return 1

    data = record_baseline(root, upstream_ref)
    run_git(root, "add", "tools/upstream_baseline.json")
    out(
        f"Updated baseline: {data['upstream_commit'][:12]} "
        f"({data['upstream_version']})"
    )

    if commit:
        commit_proc = run_git(root, "commit", "--no-edit", check=False)
        if commit_proc.returncode != 0:
            err = commit_proc.stderr.strip() or commit_proc.stdout.strip()
            out(f"Merge prepared but commit failed: {err}")
            out("Commit manually after verification.")
            return 1
        out(commit_proc.stdout.strip())

    out("")
    out("Merge finished. Next steps:")
    out("  1. python3 tools/check_project.py")
    out("  2. appstreamcli validate --no-net io.github.sexol123.qBoxflat.metainfo.xml")
    out(
        "  3. Review new upstream files/shims and update docs/policy if needed, "
        "then commit any follow-up fixes."
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--repo",
        type=Path,
        default=ROOT,
        help="Repository root (default: this checkout)",
    )
    parser.add_argument(
        "--upstream-ref",
        default=UPSTREAM_REF,
        help=f"Git ref to sync from (default: {UPSTREAM_REF})",
    )
    parser.add_argument(
        "--merge",
        action="store_true",
        help="Fetch and merge the upstream ref, recording the new baseline on a clean merge",
    )
    parser.add_argument(
        "--record-baseline",
        action="store_true",
        help=(
            "Record the merged upstream commit/version in tools/upstream_baseline.json "
            "(use after resolving a conflicted merge)"
        ),
    )
    parser.add_argument(
        "--no-fetch",
        action="store_true",
        help="Do not run git fetch upstream --tags --prune",
    )
    args = parser.parse_args(argv)

    root = args.repo.resolve()
    try:
        if args.merge:
            return merge_upstream(
                root,
                upstream_ref=args.upstream_ref,
                fetch=not args.no_fetch,
            )
        if not args.no_fetch:
            fetch_upstream(root)
        if args.record_baseline:
            data = record_baseline(root, args.upstream_ref)
            print(
                f"Recorded upstream baseline: {data['upstream_commit']} "
                f"({data['upstream_version']})"
            )
            return 0
        analysis = analyze_upstream_sync(root, upstream_ref=args.upstream_ref)
        print(format_report(analysis))
        return 1 if analysis.policy_violations else 0
    except (GitError, RuntimeError, ValueError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
