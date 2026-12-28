#!/usr/bin/env python3
"""Build a noarch RPM using the native Python dependency packages on the host."""

from __future__ import annotations

import argparse
from datetime import datetime
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from boxflat.ui_qt.branding import FORK_VERSION  # noqa: E402

MODULES = ("PyQt6.QtSvg", "serial", "yaml", "evdev", "psutil")


def rpm_dependencies() -> tuple[str, ...]:
    """Resolve installed Python module files to their owning RPM names."""
    owners = set()
    for module in MODULES:
        result = subprocess.run(
            [sys.executable, "-c", "import importlib; print(importlib.import_module(%r).__file__)" % module],
            check=True, capture_output=True, text=True,
        )
        owner = subprocess.run(
            ["rpm", "-qf", "--qf", "%{NAME}", result.stdout.strip()],
            check=True, capture_output=True, text=True,
        ).stdout.strip()
        owners.add(owner)
    return tuple(sorted(owners))


def spec_text(dependencies: tuple[str, ...], stage: Path) -> str:
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", FORK_VERSION):
        raise ValueError(f"Invalid qBoxflat version: {FORK_VERSION}")
    requires = "\n".join(f"Requires:       {name}" for name in dependencies)
    changelog_date = datetime.now().astimezone().strftime("%a %b %d %Y")
    return f"""Name:           qboxflat
Version:        {FORK_VERSION}
Release:        1%{{?dist}}
Summary:        Qt desktop application for Moza sim racing devices
License:        GPL-3.0-only
BuildArch:      noarch
{requires}

%description
qBoxflat configures Moza Racing hardware with a native Qt 6 and KDE interface.

%install
mkdir -p %{{buildroot}}
cp -a {stage}/. %{{buildroot}}/

%post
if command -v udevadm >/dev/null 2>&1; then
    udevadm control --reload-rules || :
    udevadm trigger --attr-match=subsystem=tty || :
fi

%files
/usr/bin/qboxflat
/usr/share/qboxflat
/usr/share/applications/io.github.sexol123.qBoxflat.desktop
/usr/share/metainfo/io.github.sexol123.qBoxflat.metainfo.xml
/usr/share/icons/hicolor/scalable/apps/io.github.sexol123.qBoxflat.svg
/usr/share/doc/qboxflat
/usr/lib/udev/rules.d/99-boxflat.rules

%changelog
* {changelog_date} qBoxflat contributors <sexol123@users.noreply.github.com> - {FORK_VERSION}-1
- Initial RPM packaging.
"""


def build_rpm(output_dir: Path, repo_root: Path = ROOT) -> Path:
    deps = rpm_dependencies()
    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="qboxflat-rpm-") as temp:
        top = Path(temp) / "rpmbuild"
        for folder in ("BUILD", "BUILDROOT", "RPMS", "SOURCES", "SPECS", "SRPMS"):
            (top / folder).mkdir(parents=True)
        stage = Path(temp) / "stage"
        subprocess.run(["bash", str(repo_root / "install.sh"), "add-prefix", str(stage)], cwd=repo_root, check=True)
        spec = top / "SPECS" / "qboxflat.spec"
        spec.write_text(spec_text(deps, stage), encoding="utf-8")
        subprocess.run(["rpmbuild", "-bb", "--define", f"_topdir {top}", str(spec)], check=True)
        built = next((top / "RPMS" / "noarch").glob("qboxflat-*.noarch.rpm"))
        target = output_dir / built.name
        target.write_bytes(built.read_bytes())
    return target


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "dist")
    args = parser.parse_args(argv)
    print(build_rpm(args.output_dir))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
