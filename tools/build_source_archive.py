#!/usr/bin/env python3
"""Build a deterministic source archive and SHA-256 checksum for Boxflat-Qt."""

from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from boxflat.ui_qt.branding import FORK_VERSION  # noqa: E402

# Upstream GTK screenshots stay in git for clean upstream merges, but they are
# not part of the Qt-only release source archive.
SOURCE_ARCHIVE_EXCLUDES = ("screens",)


def build_source_archive(
    output_dir: Path,
    ref: str = "HEAD",
    repo_root: Path = ROOT,
) -> tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    archive_name = f"boxflat-qt-{FORK_VERSION}.tar.gz"
    archive_path = output_dir / archive_name
    prefix = f"boxflat-qt-{FORK_VERSION}/"
    exclude_pathspecs = [f":(exclude,top){path}" for path in SOURCE_ARCHIVE_EXCLUDES]

    subprocess.run(
        [
            "git",
            "archive",
            "--format=tar.gz",
            f"--prefix={prefix}",
            f"--output={archive_path}",
            ref,
            "--",
            ".",
            *exclude_pathspecs,
        ],
        cwd=repo_root,
        check=True,
    )

    digest = hashlib.sha256(archive_path.read_bytes()).hexdigest()
    checksum_path = output_dir / f"{archive_name}.sha256"
    checksum_path.write_text(f"{digest}  {archive_name}\n", encoding="utf-8")
    return archive_path, checksum_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=ROOT / "dist",
        help="Directory for the archive and checksum (default: dist/)",
    )
    parser.add_argument("--ref", default="HEAD", help="Git ref to archive (default: HEAD)")
    args = parser.parse_args(argv)

    archive_path, checksum_path = build_source_archive(args.output_dir, args.ref)
    print(archive_path)
    print(checksum_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
