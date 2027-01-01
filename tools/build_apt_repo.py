#!/usr/bin/env python3
"""Build or update a static APT repository tree for qBoxflat .deb packages."""

from __future__ import annotations

import argparse
import email.utils
import gzip
import hashlib
import shutil
import subprocess
from pathlib import Path

ARCHITECTURES = ("all", "amd64")
SUITE = "stable"
COMPONENT = "main"

LANDING_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>qBoxflat Package Repositories</title>
  <style>
    body { font-family: system-ui, sans-serif; max-width: 780px; margin: 3rem auto; padding: 0 1rem; line-height: 1.6; }
    pre { background: #1e1e2e; color: #cdd6f4; padding: 1rem; border-radius: 8px; overflow-x: auto; }
  </style>
</head>
<body>
  <h1>qBoxflat Package Repositories</h1>
  <p>Official Linux repositories for <a href="https://github.com/sexol123/qBoxflat">qBoxflat</a>.</p>
  <h2>Debian / Ubuntu / PikaOS (APT)</h2>
  <pre>curl -fsSL https://sexol123.github.io/qBoxflat/apt/qboxflat-archive-keyring.gpg | sudo tee /usr/share/keyrings/qboxflat-archive-keyring.gpg &gt;/dev/null
echo "deb [signed-by=/usr/share/keyrings/qboxflat-archive-keyring.gpg] https://sexol123.github.io/qBoxflat/apt stable main" | sudo tee /etc/apt/sources.list.d/qboxflat.list &gt;/dev/null
sudo apt update &amp;&amp; sudo apt install qboxflat</pre>
  <h2>Fedora (DNF)</h2>
  <pre>sudo dnf config-manager addrepo --from-repofile=https://sexol123.github.io/qBoxflat/rpm/fedora/qboxflat.repo
sudo dnf install qboxflat</pre>
  <h2>openSUSE Tumbleweed (Zypper)</h2>
  <pre>sudo zypper addrepo https://sexol123.github.io/qBoxflat/rpm/opensuse/qboxflat.repo
sudo zypper refresh &amp;&amp; sudo zypper install qboxflat</pre>
  <h2>Arch Linux (pacman)</h2>
  <pre>curl -fsSL https://sexol123.github.io/qBoxflat/arch/x86_64/RPM-GPG-KEY-QBOXFLAT | sudo pacman-key --add -
sudo pacman-key --lsign-key 9FB5C0098171A6C5
printf '\n[qboxflat]\nSigLevel = Required DatabaseOptional\nServer = https://sexol123.github.io/qBoxflat/arch/$arch\n' | sudo tee -a /etc/pacman.conf &gt;/dev/null
sudo pacman -Syu qboxflat</pre>
</body>
</html>
"""


def _hash_bytes(data: bytes, algo: str) -> str:
    return hashlib.new(algo, data).hexdigest()


def build_apt_repo(
    deb_paths: list[Path],
    output_dir: Path,
    *,
    gpg_key_id: str = "",
    site_root: Path | None = None,
) -> Path:
    """Copy *.deb packages into *output_dir*, generate APT indexes, and optionally GPG-sign."""
    if not deb_paths:
        raise ValueError("At least one .deb package path is required.")

    output_dir = output_dir.resolve()
    pool_pkg_dir = output_dir / "pool" / COMPONENT / "q" / "qboxflat"
    pool_pkg_dir.mkdir(parents=True, exist_ok=True)

    for deb_path in deb_paths:
        resolved = deb_path.resolve()
        if not resolved.is_file():
            raise FileNotFoundError(f"Package not found: {resolved}")
        shutil.copy2(resolved, pool_pkg_dir / resolved.name)

    scan = subprocess.run(
        ["dpkg-scanpackages", "--multiversion", f"pool/{COMPONENT}"],
        cwd=output_dir,
        capture_output=True,
        check=True,
    )
    packages_bytes = scan.stdout
    packages_gz_bytes = gzip.compress(packages_bytes, mtime=0)

    suite_dir = output_dir / "dists" / SUITE
    comp_dir = suite_dir / COMPONENT
    indexed_files: list[tuple[str, bytes]] = []
    for arch in ARCHITECTURES:
        arch_dir = comp_dir / f"binary-{arch}"
        arch_dir.mkdir(parents=True, exist_ok=True)
        pkg_file = arch_dir / "Packages"
        pkg_gz_file = arch_dir / "Packages.gz"
        pkg_file.write_bytes(packages_bytes)
        pkg_gz_file.write_bytes(packages_gz_bytes)
        indexed_files.append((f"{COMPONENT}/binary-{arch}/Packages", packages_bytes))
        indexed_files.append((f"{COMPONENT}/binary-{arch}/Packages.gz", packages_gz_bytes))

    release_lines = [
        "Origin: qBoxflat",
        "Label: qBoxflat",
        f"Suite: {SUITE}",
        f"Codename: {SUITE}",
        f"Date: {email.utils.formatdate(usegmt=True)}",
        f"Architectures: {' '.join(ARCHITECTURES)}",
        f"Components: {COMPONENT}",
        "Description: Official APT repository for qBoxflat (Qt6/KDE Moza Racing configuration tool)",
    ]
    for header, algo in (("MD5Sum", "md5"), ("SHA1", "sha1"), ("SHA256", "sha256"), ("SHA512", "sha512")):
        release_lines.append(f"{header}:")
        for rel_path, content in indexed_files:
            release_lines.append(f" {_hash_bytes(content, algo)} {len(content):16d} {rel_path}")

    release_path = suite_dir / "Release"
    release_path.write_text("\n".join(release_lines) + "\n", encoding="utf-8")

    if gpg_key_id:
        release_gpg = suite_dir / "Release.gpg"
        inrelease = suite_dir / "InRelease"
        keyring = output_dir / "qboxflat-archive-keyring.gpg"
        ascii_key = output_dir / "KEY.gpg"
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
                str(release_gpg),
                str(release_path),
            ],
            check=True,
        )
        subprocess.run(
            [
                "gpg",
                "--batch",
                "--yes",
                "--clearsign",
                "-u",
                gpg_key_id,
                "-o",
                str(inrelease),
                str(release_path),
            ],
            check=True,
        )
        subprocess.run(
            ["gpg", "--batch", "--yes", "--export", "-o", str(keyring), gpg_key_id],
            check=True,
        )
        subprocess.run(
            ["gpg", "--batch", "--yes", "--armor", "--export", "-o", str(ascii_key), gpg_key_id],
            check=True,
        )

    if site_root is not None:
        site_root = site_root.resolve()
        site_root.mkdir(parents=True, exist_ok=True)
        (site_root / "index.html").write_text(LANDING_HTML, encoding="utf-8")
        (site_root / ".nojekyll").write_text("", encoding="utf-8")

    return output_dir


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--deb",
        action="append",
        type=Path,
        required=True,
        help="Path to a .deb package to publish (repeatable)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        required=True,
        help="APT repository root directory (e.g. gh-pages/apt)",
    )
    parser.add_argument(
        "--gpg-key-id",
        default="",
        help="Optional GPG key ID/fingerprint to sign Release/InRelease and export keyring",
    )
    parser.add_argument(
        "--site-root",
        type=Path,
        default=None,
        help="Optional GitHub Pages root directory where index.html and .nojekyll are written",
    )
    args = parser.parse_args(argv)
    repo_dir = build_apt_repo(
        args.deb,
        args.output_dir,
        gpg_key_id=args.gpg_key_id,
        site_root=args.site_root,
    )
    print(repo_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
