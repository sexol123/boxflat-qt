#!/usr/bin/env python3
"""Build or update a static Arch Linux pacman repository tree for qBoxflat."""

from __future__ import annotations

import argparse
import shutil
import subprocess
from pathlib import Path

DB_NAME = "qboxflat.db.tar.gz"


def build_arch_repo(
    pkg_paths: list[Path],
    output_dir: Path,
    *,
    gpg_key_id: str = "",
) -> Path:
    """Copy *.pkg.tar.* packages into *output_dir*, GPG-sign, and run repo-add."""
    if not pkg_paths:
        raise ValueError("At least one Arch package (.pkg.tar.*) path is required.")

    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    staged_pkgs: list[Path] = []
    for pkg_path in pkg_paths:
        resolved = pkg_path.resolve()
        if not resolved.is_file():
            raise FileNotFoundError(f"Package not found: {resolved}")
        dest = output_dir / resolved.name
        shutil.copy2(resolved, dest)
        staged_pkgs.append(dest)

    if gpg_key_id:
        for pkg in staged_pkgs:
            sig = Path(f"{pkg}.sig")
            subprocess.run(
                [
                    "gpg",
                    "--batch",
                    "--yes",
                    "--detach-sign",
                    "-u",
                    gpg_key_id,
                    "-o",
                    str(sig),
                    str(pkg),
                ],
                check=True,
            )
        key_file = output_dir / "RPM-GPG-KEY-QBOXFLAT"
        subprocess.run(
            ["gpg", "--batch", "--yes", "--armor", "--export", "-o", str(key_file), gpg_key_id],
            check=True,
        )

    cmd = ["repo-add"]
    if gpg_key_id:
        cmd.extend(["--sign", "--key", gpg_key_id])
    cmd.append(DB_NAME)
    cmd.extend(pkg.name for pkg in staged_pkgs)
    subprocess.run(cmd, cwd=output_dir, check=True)

    return output_dir


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--pkg",
        action="append",
        type=Path,
        required=True,
        help="Path to .pkg.tar.zst package (repeatable)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        required=True,
        help="Arch repository directory (e.g. gh-pages/arch/x86_64)",
    )
    parser.add_argument(
        "--gpg-key-id",
        default="",
        help="Optional GPG key ID/fingerprint for package & database signing",
    )
    args = parser.parse_args(argv)
    repo_dir = build_arch_repo(args.pkg, args.output_dir, gpg_key_id=args.gpg_key_id)
    print(repo_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
