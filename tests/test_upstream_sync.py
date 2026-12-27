"""Tests for upstream sync reporting, merge, conflicts, and baseline recording."""

from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools import upstream_policy as policy
from tools import upstream_sync as sync


UPSTREAM_MAIN_REF = "refs/remotes/upstream/main"


class SyncRepoTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        self.root = self.tmp / "repo"
        self.root.mkdir()
        self._git("init", "-q")
        self._git("checkout", "-q", "-b", "main")
        self._git("config", "user.name", "Test User")
        self._git("config", "user.email", "test@example.invalid")

    def _git(self, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
        proc = subprocess.run(
            ["git", *args],
            cwd=str(self.root),
            capture_output=True,
            text=True,
        )
        if check and proc.returncode != 0:
            self.fail(f"git {' '.join(args)} failed: {proc.stdout}\n{proc.stderr}")
        return proc

    def _write(self, rel: str, text: str) -> Path:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def _commit(self, message: str) -> str:
        self._git("add", "-A")
        self._git("commit", "-q", "-m", message)
        return self._git("rev-parse", "HEAD").stdout.strip()

    def _write_baseline(
        self,
        commit: str,
        version: str = "v1.0.0",
        synced_at: str = "2026-01-01",
    ) -> None:
        self._write(
            "tools/upstream_baseline.json",
            json.dumps(
                {
                    "upstream_commit": commit,
                    "upstream_version": version,
                    "synced_at": synced_at,
                },
                indent=2,
            )
            + "\n",
        )

    def _base_commit(self) -> str:
        self._write("data/version", "v1.0.0\n")
        self._write("boxflat/bitwise.py", "# upstream bitwise\n")
        self._write("boxflat/panels/home.py", "# upstream home\n")
        self._write("README.md", "upstream readme\n")
        return self._commit("upstream base")

    def _fork_after_base(self, base: str, *, modify_home: bool = True) -> str:
        if modify_home:
            self._write("boxflat/panels/home.py", "# fork home\n")
        self._write("boxflat/ui_qt/app.py", "# fork qt app\n")
        self._write_baseline(base)
        return self._commit("fork changes")

    def _upstream_after_base(
        self,
        base: str,
        *,
        modify_home: bool = False,
        modify_bitwise: bool = True,
        add_panel: bool = True,
        version: str = "v1.1.0",
    ) -> str:
        self._git("checkout", "-q", "-b", "upstream-work", base)
        if modify_home:
            self._write("boxflat/panels/home.py", "# upstream home v2\n")
        if modify_bitwise:
            self._write("boxflat/bitwise.py", "# upstream bitwise v2\n")
        if add_panel:
            self._write("boxflat/panels/radar.py", "# new upstream panel\n")
        self._write("data/version", f"{version}\n")
        commit = self._commit("upstream update")
        self._git("checkout", "-q", "main")
        self._git("update-ref", UPSTREAM_MAIN_REF, commit)
        return commit

    def _baseline_data(self) -> dict[str, str]:
        return json.loads(
            (self.root / "tools" / "upstream_baseline.json").read_text(encoding="utf-8")
        )


class TestUpstreamSyncReport(SyncRepoTestCase):
    def test_report_detects_overlap_new_files_and_hints(self) -> None:
        base = self._base_commit()
        self._fork_after_base(base)
        upstream_commit = self._upstream_after_base(base, modify_home=True)

        analysis = sync.analyze_upstream_sync(self.root)
        self.assertEqual(analysis.baseline_commit, base)
        self.assertEqual(analysis.upstream_commit, upstream_commit)
        self.assertEqual(analysis.baseline_version, "v1.0.0")
        self.assertEqual(analysis.upstream_version, "v1.1.0")
        self.assertEqual(analysis.upstream_ahead, 1)
        self.assertEqual(analysis.upstream_diverged, 0)
        self.assertFalse(analysis.up_to_date)
        self.assertFalse(analysis.dirty)
        self.assertEqual(analysis.policy_violations, ())

        self.assertEqual([overlap.path for overlap in analysis.overlaps], ["boxflat/panels/home.py"])
        overlap = analysis.overlaps[0]
        self.assertEqual(overlap.category, policy.CATEGORY_INTEGRATION_SEAM)
        self.assertEqual(overlap.upstream_status, "M")
        self.assertEqual(overlap.fork_status, "M")
        self.assertTrue(overlap.reason)
        self.assertTrue(overlap.tests)
        self.assertEqual([change.path for change in analysis.new_upstream_files], ["boxflat/panels/radar.py"])

        report = sync.format_report(analysis)
        self.assertIn("Overlap review", report)
        self.assertIn("boxflat/panels/home.py", report)
        self.assertIn("integration-seam", report)
        self.assertIn("hint:", report)
        self.assertIn("tests/test_qt_widgets.py", report)
        self.assertIn("New upstream files to review", report)
        self.assertIn("boxflat/panels/radar.py", report)
        self.assertIn("Upstream policy: all fork edits are classified.", report)
        self.assertIn("python3 tools/upstream_sync.py --merge", report)
        self.assertNotIn("UPSTREAM POLICY VIOLATIONS", report)

    def test_report_flags_unclassified_fork_edits_and_merge_refuses(self) -> None:
        base = self._base_commit()
        self._fork_after_base(base)
        self._upstream_after_base(base, modify_home=False)
        self._write("boxflat/bitwise.py", "# fork edit to upstream-owned file\n")
        self._commit("unclassified edit")

        analysis = sync.analyze_upstream_sync(self.root)
        self.assertEqual([change.path for change in analysis.policy_violations], ["boxflat/bitwise.py"])

        report = sync.format_report(analysis)
        self.assertIn("UPSTREAM POLICY VIOLATIONS", report)
        self.assertIn("boxflat/bitwise.py", report)
        self.assertIn("Fix the unclassified fork changes", report)

        output: list[str] = []
        rc = sync.merge_upstream(self.root, fetch=False, output=output.append)
        self.assertEqual(rc, 1)
        self.assertTrue(any("Refusing to merge" in line for line in output))
        self.assertEqual(self._baseline_data()["upstream_commit"], base)
        merge_head = self._git("rev-parse", "--verify", "-q", "MERGE_HEAD", check=False)
        self.assertNotEqual(merge_head.returncode, 0)

    def test_sync_report_on_actual_project_is_clean(self) -> None:
        project_root = Path(__file__).resolve().parents[1]
        self.assertEqual(policy.policy_errors(project_root), [])
        self.assertEqual(sync.check_baseline_diff(project_root), [])


class TestUpstreamMerge(SyncRepoTestCase):
    def test_conflict_hints_cover_all_categories(self) -> None:
        self.assertIn("fork-owned", sync.conflict_hint(policy.CATEGORY_FORK_OWNED))
        self.assertIn("Qt integration seam", sync.conflict_hint(policy.CATEGORY_INTEGRATION_SEAM))
        self.assertIn("functional patch", sync.conflict_hint(policy.CATEGORY_SHARED_PATCH))
        self.assertIn("--ours", sync.conflict_hint(policy.CATEGORY_FORK_REPLACED))
        self.assertIn("--theirs", sync.conflict_hint(None))

    def test_clean_merge_records_baseline_and_preserves_fork_changes(self) -> None:
        base = self._base_commit()
        self._fork_after_base(base)
        upstream_commit = self._upstream_after_base(base, modify_home=False)

        output: list[str] = []
        rc = sync.merge_upstream(self.root, fetch=False, output=output.append)
        self.assertEqual(rc, 0, "\n".join(output))
        self.assertTrue(any("Merge finished" in line for line in output))

        baseline = self._baseline_data()
        self.assertEqual(baseline["upstream_commit"], upstream_commit)
        self.assertEqual(baseline["upstream_version"], "v1.1.0")

        self.assertEqual(self._git("status", "--porcelain").stdout, "")
        parents = self._git("rev-list", "--parents", "-n", "1", "HEAD").stdout.split()
        self.assertEqual(len(parents), 3, "merge commit should have two parents")
        self.assertEqual(parents[2], upstream_commit)

        self.assertEqual(
            (self.root / "data" / "version").read_text(encoding="utf-8").strip(),
            "v1.1.0",
        )
        self.assertEqual(
            (self.root / "boxflat" / "panels" / "home.py").read_text(encoding="utf-8"),
            "# fork home\n",
        )
        self.assertEqual(
            (self.root / "boxflat" / "bitwise.py").read_text(encoding="utf-8"),
            "# upstream bitwise v2\n",
        )
        self.assertTrue((self.root / "boxflat" / "panels" / "radar.py").is_file())

        analysis = sync.analyze_upstream_sync(self.root)
        self.assertTrue(analysis.up_to_date)
        self.assertEqual(analysis.baseline_commit, upstream_commit)
        self.assertEqual(analysis.policy_violations, ())
        self.assertEqual(sync.check_baseline_diff(self.root), [])

        # A second merge run is a no-op and leaves the baseline file untouched.
        before = (self.root / "tools" / "upstream_baseline.json").read_bytes()
        head_before = self._git("rev-parse", "HEAD").stdout.strip()
        output.clear()
        rc = sync.merge_upstream(self.root, fetch=False, output=output.append)
        self.assertEqual(rc, 0, "\n".join(output))
        self.assertTrue(any("Baseline already current" in line for line in output))
        self.assertEqual((self.root / "tools" / "upstream_baseline.json").read_bytes(), before)
        self.assertEqual(self._git("rev-parse", "HEAD").stdout.strip(), head_before)

    def test_conflicted_merge_resolution_and_manual_baseline_record(self) -> None:
        base = self._base_commit()
        self._fork_after_base(base)
        upstream_commit = self._upstream_after_base(base, modify_home=True)

        output: list[str] = []
        rc = sync.merge_upstream(self.root, fetch=False, output=output.append)
        self.assertEqual(rc, 1)
        self.assertTrue(any("Merge has conflicts" in line for line in output))
        self.assertTrue(any("--record-baseline --no-fetch" in line for line in output))
        self.assertEqual(self._baseline_data()["upstream_commit"], base)
        merge_head = self._git("rev-parse", "MERGE_HEAD").stdout.strip()
        self.assertEqual(merge_head, upstream_commit)
        unmerged = self._git("diff", "--name-only", "--diff-filter=U").stdout.splitlines()
        self.assertEqual(unmerged, ["boxflat/panels/home.py"])

        self._write("boxflat/panels/home.py", "# merged home\n")
        self._git("add", "boxflat/panels/home.py")
        recorded = sync.record_baseline(self.root, synced_at="2026-02-02")
        self.assertEqual(recorded["upstream_commit"], upstream_commit)
        self.assertEqual(recorded["upstream_version"], "v1.1.0")
        self.assertEqual(recorded["synced_at"], "2026-02-02")
        self._git("add", "tools/upstream_baseline.json")
        self._git("commit", "-q", "--no-edit")
        self.assertEqual(self._git("status", "--porcelain").stdout, "")

        self.assertEqual(
            (self.root / "boxflat" / "panels" / "home.py").read_text(encoding="utf-8"),
            "# merged home\n",
        )
        analysis = sync.analyze_upstream_sync(self.root)
        self.assertTrue(analysis.up_to_date)
        self.assertEqual(analysis.policy_violations, ())
        self.assertEqual(sync.check_baseline_diff(self.root), [])

    def test_record_baseline_requires_upstream_to_be_merged(self) -> None:
        base = self._base_commit()
        self._fork_after_base(base)
        self._upstream_after_base(base, modify_home=False)
        with self.assertRaises(RuntimeError):
            sync.record_baseline(self.root)

    def test_worktree_policy_check_flags_tracked_and_staged_changes(self) -> None:
        base = self._base_commit()
        self._fork_after_base(base)
        self.assertEqual(sync.check_baseline_diff(self.root), [])

        # Untracked scratch files do not affect the gate.
        self._write("scratch.tmp", "scratch\n")
        self.assertEqual(sync.check_baseline_diff(self.root), [])

        self._write("boxflat/bitwise.py", "# unclassified working-tree edit\n")
        self._write("notes.txt", "scratch\n")
        self._git("add", "notes.txt")
        self._write("tests/test_scratch_new.py", "# classified fork path\n")
        self._git("add", "tests/test_scratch_new.py")
        errors = sync.check_baseline_diff(self.root)
        self.assertTrue(any("boxflat/bitwise.py" in err for err in errors), errors)
        self.assertTrue(any("notes.txt" in err for err in errors), errors)
        self.assertFalse(any("tests/test_scratch_new.py" in err for err in errors), errors)
        self.assertFalse(any("boxflat/ui_qt/app.py" in err for err in errors), errors)

        self._git("reset", "-q", "--hard", "HEAD")
        for rel in ("scratch.tmp", "notes.txt", "tests/test_scratch_new.py"):
            path = self.root / rel
            if path.exists():
                path.unlink()
        self.assertEqual(sync.check_baseline_diff(self.root), [])

    def test_check_baseline_diff_is_noop_outside_git(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "tools").mkdir()
            (root / "data").mkdir()
            (root / "data" / "version").write_text("v1.0.0\n", encoding="utf-8")
            (root / "tools" / "upstream_baseline.json").write_text(
                json.dumps(
                    {
                        "upstream_commit": "c" * 40,
                        "upstream_version": "v1.0.0",
                        "synced_at": "2026-01-01",
                    }
                ),
                encoding="utf-8",
            )
            self.assertEqual(sync.check_baseline_diff(root), [])

    def test_fetch_upstream_requires_remote_and_fetches_local_remote(self) -> None:
        commit = self._base_commit()
        with self.assertRaises(sync.GitError):
            sync.fetch_upstream(self.root)

        bare = self.tmp / "upstream.git"
        self._git("init", "--bare", "-q", str(bare))
        self._git("remote", "add", "upstream", str(bare))
        self._git("push", "-q", "upstream", f"{commit}:refs/heads/main")
        self._git("update-ref", "-d", UPSTREAM_MAIN_REF, check=False)

        sync.fetch_upstream(self.root)
        fetched = self._git("rev-parse", f"{UPSTREAM_MAIN_REF}^{{commit}}").stdout.strip()
        self.assertEqual(fetched, commit)


if __name__ == "__main__":
    unittest.main()
