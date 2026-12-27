"""Tests for upstream baseline and fork path-ownership policy."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tools import upstream_policy as policy


ROOT = Path(__file__).resolve().parents[1]


class TestUpstreamPolicy(unittest.TestCase):
    def test_project_policy_and_baseline_are_valid(self) -> None:
        self.assertEqual(policy.policy_errors(ROOT), [])

    def test_required_categories_reference_existing_tests(self) -> None:
        for entry in policy.FILE_POLICY:
            self.assertIn(entry.category, policy.CATEGORIES, entry.path)
            self.assertTrue(entry.reason.strip(), entry.path)
            if entry.category in policy.CATEGORIES_REQUIRING_TESTS:
                self.assertTrue(entry.tests, f"{entry.path} must reference a regression test")
                for test_rel in entry.tests:
                    self.assertTrue((ROOT / test_rel).is_file(), f"Missing test: {test_rel}")

    def test_policy_entries_are_unique_and_paths_exist(self) -> None:
        paths = [policy.normalize_path(entry.path) for entry in policy.FILE_POLICY]
        self.assertEqual(len(paths), len(set(paths)))
        for entry in policy.FILE_POLICY:
            target = ROOT / entry.path
            if entry.is_prefix:
                self.assertTrue(target.is_dir(), entry.path)
            else:
                self.assertTrue(target.is_file(), entry.path)

    def test_normalize_path(self) -> None:
        self.assertEqual(policy.normalize_path("./flatpak/app.yml"), "flatpak/app.yml")
        self.assertEqual(policy.normalize_path("/boxflat/ui_qt/app.py"), "boxflat/ui_qt/app.py")
        self.assertEqual(policy.normalize_path(".\\tests\\test_x.py"), "tests/test_x.py")
        self.assertEqual(policy.normalize_path("boxflat\\ui_qt\\app.py"), "boxflat/ui_qt/app.py")

    def test_classification_of_known_paths(self) -> None:
        expected = {
            "boxflat/ui_qt/app.py": policy.CATEGORY_FORK_OWNED,
            "boxflat/curve.py": policy.CATEGORY_FORK_OWNED,
            "docs/upstream-sync.md": policy.CATEGORY_FORK_OWNED,
            "flatpak/io.github.sexol123.boxflat-qt.yml": policy.CATEGORY_FORK_OWNED,
            "tests/test_upstream_policy.py": policy.CATEGORY_FORK_OWNED,
            "tools/upstream_policy.py": policy.CATEGORY_FORK_OWNED,
            "entrypoint.py": policy.CATEGORY_INTEGRATION_SEAM,
            "boxflat/widgets/__init__.py": policy.CATEGORY_INTEGRATION_SEAM,
            "boxflat/panels/home.py": policy.CATEGORY_INTEGRATION_SEAM,
            "boxflat/panels/others.py": policy.CATEGORY_INTEGRATION_SEAM,
            "boxflat/panels/presets.py": policy.CATEGORY_INTEGRATION_SEAM,
            "boxflat/panels/settings_panel.py": policy.CATEGORY_INTEGRATION_SEAM,
            "boxflat/panels/handbrake.py": policy.CATEGORY_SHARED_PATCH,
            "boxflat/panels/pedals.py": policy.CATEGORY_SHARED_PATCH,
            "boxflat/preset_handler.py": policy.CATEGORY_SHARED_PATCH,
            "README.md": policy.CATEGORY_FORK_REPLACED,
            "install.sh": policy.CATEGORY_FORK_REPLACED,
        }
        for path, category in expected.items():
            entry = policy.classify_path(path)
            self.assertIsNotNone(entry, path)
            self.assertEqual(entry.category, category, path)

    def test_upstream_owned_paths_are_unclassified(self) -> None:
        for path in (
            "boxflat/bitwise.py",
            "boxflat/connection_manager.py",
            "boxflat/panels/dash.py",
            "boxflat/panels/wheel.py",
            "boxflat/app.py",
            "boxflat/widgets/row.py",
            "data/version",
            "io.github.lawstorant.boxflat.desktop",
            "unknown/new_file.py",
        ):
            self.assertIsNone(policy.classify_path(path), path)

    def test_prefix_entries_match_nested_files(self) -> None:
        for path in (
            "docs/upstream-sync.md",
            "flatpak/subdir/file.yml",
            "boxflat/ui_qt/nested/helper.py",
            ".agents/skills/boxflat-qt-workflow/SKILL.md",
        ):
            self.assertIsNotNone(policy.classify_path(path), path)

    def test_baseline_validation_reports_invalid_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "data").mkdir()
            (root / "data" / "version").write_text("v1.2.3\n", encoding="utf-8")
            (root / "tools").mkdir()
            baseline_file = root / "tools" / "upstream_baseline.json"

            self.assertIn("Missing upstream baseline file", " ".join(policy.baseline_errors(root)))

            baseline_file.write_text(
                json.dumps(
                    {
                        "upstream_commit": "not-a-sha",
                        "upstream_version": "1.2.3",
                        "synced_at": "2026-13-99",
                    }
                ),
                encoding="utf-8",
            )
            errors = policy.baseline_errors(root)
            self.assertTrue(any("Invalid upstream baseline commit" in err for err in errors), errors)
            self.assertTrue(any("Invalid upstream baseline version" in err for err in errors), errors)
            self.assertTrue(any("Invalid upstream baseline synced_at" in err for err in errors), errors)

            baseline_file.write_text(
                json.dumps(
                    {
                        "upstream_commit": "a" * 40,
                        "upstream_version": "v9.9.9",
                        "synced_at": "2026-12-27",
                    }
                ),
                encoding="utf-8",
            )
            errors = policy.baseline_errors(root)
            self.assertTrue(any("Upstream baseline version mismatch" in err for err in errors), errors)

    def test_write_and_load_baseline_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            data = policy.write_baseline(root, "b" * 40, "v1.37.2", "2026-12-27")
            self.assertEqual(
                data,
                {
                    "upstream_commit": "b" * 40,
                    "upstream_version": "v1.37.2",
                    "synced_at": "2026-12-27",
                },
            )
            self.assertEqual(policy.load_baseline(root), data)
            self.assertEqual(
                policy.load_baseline(root)["upstream_commit"],
                "b" * 40,
            )


if __name__ == "__main__":
    unittest.main()
