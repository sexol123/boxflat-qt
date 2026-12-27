"""Tests for the deterministic source release archive builder."""

from __future__ import annotations

import hashlib
import subprocess
import tarfile
import tempfile
import unittest
from pathlib import Path

from boxflat.ui_qt.branding import FORK_VERSION
from tools.build_source_archive import build_source_archive


class TestSourceArchive(unittest.TestCase):
    def _make_repo(self, root: Path) -> None:
        root.mkdir(parents=True, exist_ok=True)
        (root / "install.sh").write_text("#!/usr/bin/env bash\n", encoding="utf-8")
        (root / "LICENSE").write_text("GPL-3.0-only\n", encoding="utf-8")
        flatpak_dir = root / "flatpak"
        flatpak_dir.mkdir()
        (flatpak_dir / "io.github.sexol123.boxflat-qt.yml").write_text(
            "id: io.github.sexol123.boxflat-qt\n", encoding="utf-8"
        )
        (root / "screens" / "flathub").mkdir(parents=True)
        (root / "screens" / "flathub" / "base.png").write_bytes(b"gtk screenshot")
        (root / "screens-qt").mkdir()
        (root / "screens-qt" / "1.png").write_bytes(b"qt screenshot")
        subprocess.run(["git", "init", "-q"], cwd=root, check=True)
        subprocess.run(["git", "add", "."], cwd=root, check=True)
        subprocess.run(
            [
                "git",
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.invalid",
                "commit",
                "-q",
                "-m",
                "fixture",
            ],
            cwd=root,
            check=True,
        )

    def test_archive_is_reproducible_and_excludes_untracked_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            repo = tmp / "repo"
            self._make_repo(repo)
            (repo / "untracked-secret.txt").write_text("do not ship\n", encoding="utf-8")

            archive1, checksum1 = build_source_archive(tmp / "out1", repo_root=repo)
            archive2, checksum2 = build_source_archive(tmp / "out2", repo_root=repo)

            expected_name = f"boxflat-qt-{FORK_VERSION}.tar.gz"
            self.assertEqual(archive1.name, expected_name)
            self.assertEqual(checksum1.name, f"{expected_name}.sha256")

            bytes1 = archive1.read_bytes()
            bytes2 = archive2.read_bytes()
            self.assertEqual(bytes1, bytes2)

            digest = hashlib.sha256(bytes1).hexdigest()
            self.assertEqual(checksum1.read_text(encoding="utf-8"), f"{digest}  {expected_name}\n")
            self.assertEqual(checksum2.read_text(encoding="utf-8"), f"{digest}  {expected_name}\n")

            with tarfile.open(archive1, "r:gz") as tar:
                names = tar.getnames()
            prefix = f"boxflat-qt-{FORK_VERSION}/"
            root_entry = f"boxflat-qt-{FORK_VERSION}"
            self.assertTrue(
                all(name == root_entry or name.startswith(prefix) for name in names),
                names,
            )
            self.assertIn(f"{prefix}install.sh", names)
            self.assertIn(f"{prefix}LICENSE", names)
            self.assertIn(f"{prefix}flatpak/io.github.sexol123.boxflat-qt.yml", names)
            self.assertNotIn(f"{prefix}untracked-secret.txt", names)
            self.assertFalse(any(".git/" in name for name in names))
            self.assertFalse(
                any(name == f"{prefix}screens" or name.startswith(f"{prefix}screens/") for name in names),
                names,
            )
            self.assertIn(f"{prefix}screens-qt/1.png", names)


if __name__ == "__main__":
    unittest.main()
