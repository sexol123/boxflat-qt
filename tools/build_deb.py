#!/usr/bin/env python3
"""Build an architecture-independent Debian package from the native installer."""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from boxflat.ui_qt.branding import FORK_VERSION  # noqa: E402

PACKAGE_NAME = "qboxflat"
PACKAGE_REVISION = "1"
DEBIAN_VERSION_RE = re.compile(r"^[0-9][A-Za-z0-9.+:~-]*$")
PACKAGE_DEPENDENCIES = (
    "python3",
    "python3-pyqt6",
    "python3-pyqt6.qtsvg",
    "python3-serial",
    "python3-yaml",
    "python3-evdev",
    "python3-psutil",
)
POSTINST = """#!/bin/sh
set -e

if [ "$1" = configure ] && command -v udevadm >/dev/null 2>&1; then
    udevadm control --reload-rules || true
    udevadm trigger --attr-match=subsystem=tty || true
fi

exit 0
"""


def build_deb(output_dir: Path, repo_root: Path = ROOT) -> Path:
    """Stage the Qt-only native install and pack it as a Debian binary package."""
    version = f"{FORK_VERSION}-{PACKAGE_REVISION}"
    if not DEBIAN_VERSION_RE.fullmatch(version):
        raise ValueError(f"Invalid Debian package version: {version!r}")

    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    package_path = output_dir / f"{PACKAGE_NAME}_{version}_all.deb"

    with tempfile.TemporaryDirectory(prefix="qboxflat-deb-") as temporary_dir:
        staging_root = Path(temporary_dir) / "root"
        subprocess.run(
            ["bash", str(repo_root / "install.sh"), "add-prefix", str(staging_root)],
            cwd=repo_root,
            check=True,
        )

        control_dir = staging_root / "DEBIAN"
        control_dir.mkdir()
        depends = ", ".join(PACKAGE_DEPENDENCIES)
        (control_dir / "control").write_text(
            "\n".join(
                (
                    f"Package: {PACKAGE_NAME}",
                    f"Version: {version}",
                    "Section: utils",
                    "Priority: optional",
                    "Architecture: all",
                    "Maintainer: qBoxflat contributors <sexol123@users.noreply.github.com>",
                    f"Depends: {depends}",
                    "Homepage: https://github.com/sexol123/qBoxflat",
                    "Description: Qt desktop application for Moza sim racing devices",
                    " qBoxflat configures Moza Racing hardware with a native Qt 6 and KDE interface.",
                    " It includes the application, desktop integration, documentation, and udev rules.",
                    "",
                )
            ),
            encoding="utf-8",
        )
        postinst = control_dir / "postinst"
        postinst.write_text(POSTINST, encoding="utf-8")
        postinst.chmod(0o755)
        shutil.copyfile(
            repo_root / "packaging" / "debian" / "copyright",
            staging_root / "usr" / "share" / "doc" / PACKAGE_NAME / "copyright",
        )

        subprocess.run(
            [
                "dpkg-deb",
                "--root-owner-group",
                "--build",
                str(staging_root),
                str(package_path),
            ],
            cwd=repo_root,
            check=True,
        )

    return package_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=ROOT / "dist",
        help="Directory for the package (default: dist/)",
    )
    args = parser.parse_args(argv)
    package_path = build_deb(args.output_dir)
    print(package_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
