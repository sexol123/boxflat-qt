#!/usr/bin/env python3
"""Build or update a static RPM repository tree (Fedora / openSUSE) for qBoxflat."""

from __future__ import annotations

import argparse
import shutil
import subprocess
from pathlib import Path

BASE_PAGES_URL = "https://sexol123.github.io/qBoxflat"


def render_repo_file(*, repo_id: str, name: str, base_url: str, key_filename: str = "RPM-GPG-KEY-QBOXFLAT") -> str:
    """Return a .repo configuration file for DNF and Zypper."""
    clean_url = base_url.rstrip("/")
    return (
        f"[{repo_id}]\n"
        f"name={name}\n"
        f"baseurl={clean_url}\n"
        "enabled=1\n"
        "gpgcheck=1\n"
        "repo_gpgcheck=1\n"
        f"gpgkey={clean_url}/{key_filename}\n"
    )


def build_rpm_repo(
    rpm_paths: list[Path],
    output_dir: Path,
    *,
    distro: str,
    gpg_key_id: str = "",
    base_url: str = "",
) -> Path:
    """Copy *.rpm packages into *output_dir*, run createrepo_c, and optionally GPG-sign."""
    if not rpm_paths:
        raise ValueError("At least one .rpm package path is required.")

    output_dir = output_dir.resolve()
    packages_dir = output_dir / "packages"
    packages_dir.mkdir(parents=True, exist_ok=True)

    for rpm_path in rpm_paths:
        resolved = rpm_path.resolve()
        if not resolved.is_file():
            raise FileNotFoundError(f"Package not found: {resolved}")
        shutil.copy2(resolved, packages_dir / resolved.name)

    subprocess.run(
        ["createrepo_c", "--update", "."],
        cwd=output_dir,
        check=True,
    )

    resolved_base_url = base_url or f"{BASE_PAGES_URL}/rpm/{distro}"
    (output_dir / "qboxflat.repo").write_text(
        render_repo_file(
            repo_id="qboxflat",
            name=f"qBoxflat ({distro})",
            base_url=resolved_base_url,
        ),
        encoding="utf-8",
    )

    if gpg_key_id:
        repomd = output_dir / "repodata" / "repomd.xml"
        repomd_asc = output_dir / "repodata" / "repomd.xml.asc"
        key_file = output_dir / "RPM-GPG-KEY-QBOXFLAT"
        subprocess.run(
            [
                "gpg",
                "--batch",
                "--yes",
                "--armor",
                "--detach-sign",
                "-u",
                gpg_key_id,
                "-o",
                str(repomd_asc),
                str(repomd),
            ],
            check=True,
        )
        subprocess.run(
            ["gpg", "--batch", "--yes", "--armor", "--export", "-o", str(key_file), gpg_key_id],
            check=True,
        )

    return output_dir


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rpm", action="append", type=Path, required=True, help="Path to .rpm package (repeatable)")
    parser.add_argument("--distro", required=True, choices=("fedora", "opensuse"), help="Target RPM distribution")
    parser.add_argument("--output-dir", type=Path, required=True, help="Output directory (e.g. gh-pages/rpm/fedora)")
    parser.add_argument("--gpg-key-id", default="", help="Optional GPG key ID/fingerprint for repomd.xml signing")
    parser.add_argument("--base-url", default="", help="Public baseurl written into qboxflat.repo")
    args = parser.parse_args(argv)
    repo_dir = build_rpm_repo(
        args.rpm,
        args.output_dir,
        distro=args.distro,
        gpg_key_id=args.gpg_key_id,
        base_url=args.base_url,
    )
    print(repo_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
