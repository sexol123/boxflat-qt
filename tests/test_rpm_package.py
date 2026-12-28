from __future__ import annotations

import unittest
from pathlib import Path

from tools.build_rpm import MODULES, spec_text


class TestRpmPackage(unittest.TestCase):
    def test_spec_declares_noarch_payload_dependencies_and_integration(self):
        spec = spec_text(("python3-pyqt6", "python3-evdev"), Path("/tmp/stage"))
        self.assertIn("BuildArch:      noarch", spec)
        self.assertIn("Requires:       python3-pyqt6", spec)
        self.assertIn("Requires:       python3-evdev", spec)
        self.assertIn("/usr/lib/udev/rules.d/99-boxflat.rules", spec)
        self.assertIn("/usr/share/qboxflat", spec)
        self.assertIn("udevadm control --reload-rules", spec)
        self.assertIn("%changelog", spec)
        self.assertEqual(MODULES, ("PyQt6.QtSvg", "serial", "yaml", "evdev", "psutil"))


if __name__ == "__main__":
    unittest.main()
