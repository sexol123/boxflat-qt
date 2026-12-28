from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

from tools.bump_release import ReleaseBumpError, bump_release_files


class TestBumpRelease(unittest.TestCase):
    def _fixture(self, root: Path) -> None:
        branding = root / "boxflat/ui_qt/branding.py"
        branding.parent.mkdir(parents=True)
        branding.write_text('FORK_VERSION = "0.2.0"\nQT_PORT_VERSION = FORK_VERSION\n', encoding="utf-8")
        (root / "snap").mkdir()
        (root / "snap/snapcraft.yaml").write_text("name: qboxflat\nversion: '0.2.0'\n", encoding="utf-8")
        metainfo = root / "io.github.sexol123.qBoxflat.metainfo.xml"
        metainfo.write_text(
            "<?xml version=\"1.0\"?>\n"
            "<component><releases>\n"
            '    <release version="0.2.0" date="2026-12-27">\n'
            "      <description><p>Previous release.</p></description>\n"
            "    </release>\n"
            "  </releases></component>\n",
            encoding="utf-8",
        )

    def test_bump_updates_canonical_version_and_prepends_appstream_notes(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self._fixture(root)

            previous = bump_release_files(
                "0.3.0",
                ["A new feature", "Support & improvements"],
                release_date="2027-01-02",
                root=root,
            )

            self.assertEqual(previous, "0.2.0")
            branding = (root / "boxflat/ui_qt/branding.py").read_text(encoding="utf-8")
            self.assertIn('FORK_VERSION = "0.3.0"', branding)
            self.assertIn("version: '0.3.0'", (root / "snap/snapcraft.yaml").read_text())
            metadata = ET.parse(root / "io.github.sexol123.qBoxflat.metainfo.xml")
            releases = metadata.getroot().findall("./releases/release")
            self.assertEqual([entry.attrib["version"] for entry in releases], ["0.3.0", "0.2.0"])
            self.assertEqual(releases[0].attrib["date"], "2027-01-02")
            self.assertEqual(
                [item.text for item in releases[0].findall("./description/ul/li")],
                ["A new feature", "Support & improvements"],
            )

    def test_rejects_bad_or_non_increasing_version_without_writing(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self._fixture(root)
            branding_path = root / "boxflat/ui_qt/branding.py"
            before = branding_path.read_text(encoding="utf-8")

            for version in ("0.2.0", "0.1.9", "v0.3.0", "0.3"):
                with self.subTest(version=version), self.assertRaises(ReleaseBumpError):
                    bump_release_files(version, ["Note"], root=root)
            self.assertEqual(branding_path.read_text(encoding="utf-8"), before)

    def test_rejects_appstream_drift_before_writing(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self._fixture(root)
            metadata_path = root / "io.github.sexol123.qBoxflat.metainfo.xml"
            metadata_path.write_text(
                metadata_path.read_text(encoding="utf-8").replace('version="0.2.0"', 'version="0.1.0"'),
                encoding="utf-8",
            )
            branding_path = root / "boxflat/ui_qt/branding.py"
            before = branding_path.read_text(encoding="utf-8")

            with self.assertRaises(ReleaseBumpError):
                bump_release_files("0.3.0", ["Note"], root=root)
            self.assertEqual(branding_path.read_text(encoding="utf-8"), before)


if __name__ == "__main__":
    unittest.main()
