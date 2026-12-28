from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path

from boxflat.ui_qt.branding import FORK_VERSION
from tools.build_deb import PACKAGE_DEPENDENCIES, build_deb


ROOT = Path(__file__).resolve().parents[1]


class TestDebPackage(unittest.TestCase):
    def test_builds_qt_only_architecture_independent_package(self):
        with tempfile.TemporaryDirectory() as temporary_dir:
            output_dir = Path(temporary_dir) / "dist"
            package = build_deb(output_dir)

            self.assertEqual(package.name, f"qboxflat_{FORK_VERSION}-1_all.deb")
            self.assertTrue(package.is_file())
            fields = subprocess.run(
                ["dpkg-deb", "--field", str(package)],
                check=True,
                capture_output=True,
                text=True,
            ).stdout
            self.assertIn(f"Version: {FORK_VERSION}-1", fields)
            self.assertIn("Architecture: all", fields)
            self.assertIn("Package: qboxflat", fields)
            for dependency in PACKAGE_DEPENDENCIES:
                self.assertIn(dependency, fields)

            contents = subprocess.run(
                ["dpkg-deb", "--contents", str(package)],
                check=True,
                capture_output=True,
                text=True,
            ).stdout
            for path in (
                "usr/bin/qboxflat",
                "usr/share/qboxflat/boxflat/ui_qt/app.py",
                "usr/share/applications/io.github.sexol123.qBoxflat.desktop",
                "usr/share/metainfo/io.github.sexol123.qBoxflat.metainfo.xml",
                "usr/lib/udev/rules.d/99-boxflat.rules",
                "usr/share/doc/qboxflat/LICENSE",
                "usr/share/doc/qboxflat/copyright",
            ):
                self.assertIn(path, contents)
            self.assertNotIn("usr/share/qboxflat/boxflat/app.py", contents)
            self.assertNotIn("usr/share/qboxflat/boxflat/widgets/advance_row.py", contents)

            with tempfile.TemporaryDirectory() as control_dir:
                subprocess.run(
                    ["dpkg-deb", "--control", str(package), control_dir],
                    check=True,
                )
                postinst = Path(control_dir) / "postinst"
                self.assertTrue(postinst.stat().st_mode & 0o111)
                self.assertIn("udevadm control --reload-rules", postinst.read_text())


if __name__ == "__main__":
    unittest.main()
