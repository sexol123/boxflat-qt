import configparser
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

import yaml

import tools.check_project as check_project


ROOT = Path(__file__).resolve().parents[1]


class TestProjectConsistency(unittest.TestCase):
    def test_required_files_exist(self):
        self.assertEqual(check_project.check_required_files(), [])

    def test_version_sync_between_data_and_metainfo(self):
        self.assertEqual(check_project.check_version_sync(), [])

    def test_shell_scripts_have_valid_syntax(self):
        self.assertEqual(check_project.check_shell_scripts(), [])

    def test_core_backend_and_pure_panels_have_no_direct_ui_imports(self):
        self.assertEqual(check_project.check_architecture_purity(), [])

    def test_yaml_data_files_are_valid(self):
        self.assertEqual(check_project.check_yaml_data(), [])

    def test_desktop_entry_contains_expected_fields(self):
        desktop_path = ROOT / "io.github.lawstorant.boxflat.desktop"
        parser = configparser.ConfigParser(interpolation=None)
        parser.read(desktop_path, encoding="utf-8")

        self.assertIn("Desktop Entry", parser)
        entry = parser["Desktop Entry"]
        self.assertEqual(entry.get("Type"), "Application")
        self.assertEqual(entry.get("Name"), "Boxflat")
        self.assertEqual(entry.get("Exec"), "boxflat")
        self.assertEqual(entry.get("Icon"), "io.github.lawstorant.boxflat")
        self.assertEqual(entry.get("StartupWMClass"), "io.github.lawstorant.boxflat")

    def test_qt_desktop_entry_and_autostart_contain_expected_fields(self):
        from boxflat.ui_qt.branding import APP_NAME, QT_APP_ID

        qt_desktop = ROOT / f"{QT_APP_ID}.desktop"
        self.assertTrue(qt_desktop.is_file(), f"Missing {qt_desktop.name}")
        self.assertTrue(qt_desktop.stat().st_mode & 0o111, f"{qt_desktop.name} must be executable")
        parser = configparser.ConfigParser(interpolation=None)
        parser.read(qt_desktop, encoding="utf-8")

        self.assertIn("Desktop Entry", parser)
        entry = parser["Desktop Entry"]
        self.assertEqual(entry.get("Type"), "Application")
        self.assertEqual(entry.get("Name"), APP_NAME)
        self.assertEqual(entry.get("Exec"), "qboxflat")
        self.assertEqual(entry.get("Icon"), QT_APP_ID)
        self.assertEqual(entry.get("StartupWMClass"), QT_APP_ID)
        self.assertIn("Qt", entry.get("Categories", ""))
        self.assertIn("KDE", entry.get("Categories", ""))

        qt_autostart = ROOT / "data" / "autostart-qboxflat.desktop"
        auto_parser = configparser.ConfigParser(interpolation=None)
        auto_parser.read(qt_autostart, encoding="utf-8")
        self.assertEqual(auto_parser["Desktop Entry"].get("Name"), APP_NAME)
        self.assertEqual(auto_parser["Desktop Entry"].get("Icon"), QT_APP_ID)
        self.assertEqual(auto_parser["Desktop Entry"].get("Exec"), "qboxflat --autostart")

    def test_boxflat_qt_wrapper_is_executable_and_passes_ui_qt(self):
        script = ROOT / "qboxflat.sh"
        self.assertTrue(script.is_file())
        self.assertTrue(script.stat().st_mode & 0o111, "qboxflat.sh must be executable")
        content = script.read_text(encoding="utf-8")
        self.assertIn("--ui qt", content)

    def test_autostart_desktop_entry_contains_autostart_flag(self):
        autostart_path = ROOT / "data" / "autostart.desktop"
        parser = configparser.ConfigParser(interpolation=None)
        parser.read(autostart_path, encoding="utf-8")

        self.assertIn("Desktop Entry", parser)
        self.assertIn("--autostart", parser["Desktop Entry"].get("Exec", ""))

    def test_udev_rules_include_moza_vid_and_uinput(self):
        rules = (ROOT / "udev" / "99-boxflat.rules").read_text(encoding="utf-8")
        self.assertIn('ATTRS{idVendor}=="346e"', rules)
        self.assertIn("ttyACM*", rules)
        self.assertIn('ACTION=="add|change"', rules)
        self.assertIn('KERNEL=="uinput"', rules)

    def test_metainfo_id_matches_desktop_launchable(self):
        tree = ET.parse(ROOT / "io.github.lawstorant.boxflat.metainfo.xml")
        root = tree.getroot()
        app_id = root.findtext("id")
        launchable = root.findtext("launchable")
        self.assertEqual(app_id, "io.github.lawstorant.boxflat")
        self.assertEqual(launchable, f"{app_id}.desktop")

    def test_qt_metainfo_contains_fork_metadata(self):
        from boxflat.ui_qt.branding import (
            APP_LICENSE,
            APP_NAME,
            FORK_AUTHOR,
            FORK_REPO_URL,
            FORK_VERSION,
            QT_APP_ID,
        )

        root = ET.parse(ROOT / "io.github.sexol123.qBoxflat.metainfo.xml").getroot()
        self.assertEqual(root.attrib.get("type"), "desktop-application")
        self.assertEqual(root.findtext("id"), QT_APP_ID)
        self.assertEqual(root.findtext("name"), APP_NAME)
        self.assertEqual(root.findtext("project_license"), APP_LICENSE)
        self.assertEqual(root.findtext("developer/name"), FORK_AUTHOR)
        self.assertEqual(root.findtext("launchable"), f"{QT_APP_ID}.desktop")
        releases = root.findall("./releases/release")
        self.assertTrue(releases)
        self.assertEqual(releases[0].attrib.get("version"), FORK_VERSION)
        images = [el.text or "" for el in root.findall("./screenshots/screenshot/image")]
        self.assertTrue(images)
        self.assertTrue(all("screens-qt/" in image for image in images))
        url_types = {el.attrib.get("type"): (el.text or "") for el in root.findall("url")}
        self.assertEqual(url_types.get("homepage"), FORK_REPO_URL)
        self.assertEqual(url_types.get("bugtracker"), f"{FORK_REPO_URL}/issues")

    def test_flatpak_manifest_and_requirements_are_consistent(self):
        from boxflat.ui_qt.branding import QT_APP_ID

        manifest = yaml.safe_load(
            (ROOT / "flatpak" / "io.github.sexol123.qBoxflat.yml").read_text(encoding="utf-8")
        )
        self.assertEqual(manifest.get("id"), QT_APP_ID)
        self.assertEqual(manifest.get("command"), "qboxflat")
        self.assertEqual(manifest.get("runtime"), "org.kde.Platform")
        self.assertEqual(manifest.get("sdk"), "org.kde.Sdk")
        self.assertEqual(manifest.get("base"), "com.riverbankcomputing.PyQt.BaseApp")
        self.assertEqual(manifest.get("runtime-version"), "6.11")
        self.assertEqual(manifest.get("base-version"), "6.11")

        finish_args = set(manifest.get("finish-args") or [])
        for required in (
            "--socket=wayland",
            "--socket=fallback-x11",
            "--device=all",
            "--persist=.config",
            "--talk-name=org.freedesktop.Flatpak",
            "--talk-name=org.kde.StatusNotifierWatcher",
            "--talk-name=org.freedesktop.Notifications",
        ):
            self.assertIn(required, finish_args)

        modules = manifest.get("modules") or []
        self.assertIn("python3-requirements.yaml", modules)
        app_module = next(m for m in modules if isinstance(m, dict) and m.get("name") == "qboxflat")
        commands = app_module.get("build-commands") or []
        self.assertTrue(
            any(
                "install.sh add-prefix" in command and "flatpak" in command and "no-udev" in command
                for command in commands
            ),
            commands,
        )
        dir_sources = [s for s in app_module.get("sources", []) if s.get("type") == "dir"]
        self.assertEqual([s.get("path") for s in dir_sources], [".."])
        skip = set(dir_sources[0].get("skip") or [])
        for excluded in (".git", ".flatpak-builder", "flatpak-build-dir", "flatpak-repo", "dist"):
            self.assertIn(excluded, skip)

        requirements = yaml.safe_load(
            (ROOT / "flatpak" / "python3-requirements.yaml").read_text(encoding="utf-8")
        )
        req_modules = {m.get("name"): m for m in requirements.get("modules", [])}
        for expected in ("python3-evdev", "python3-pyserial", "python3-PyYAML", "python3-psutil"):
            self.assertIn(expected, req_modules)
            module = req_modules[expected]
            self.assertIn("--prefix=${FLATPAK_DEST}", " ".join(module.get("build-commands", [])))
            sources = module.get("sources") or []
            self.assertTrue(sources)
            for source in sources:
                self.assertTrue(str(source.get("url", "")).startswith("https://"))
                self.assertRegex(str(source.get("sha256", "")), r"^[0-9a-f]{64}$")

        self.assertEqual(check_project.check_flatpak_metadata(), [])

    def test_ci_and_release_workflows_cover_flatpak_and_archive(self):
        ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        release = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
        for workflow in (ci, release):
            self.assertIn("appstreamcli validate --no-net io.github.sexol123.qBoxflat.metainfo.xml", workflow)
            self.assertIn("python3 tools/check_project.py", workflow)
            self.assertIn("actions/checkout@v6", workflow)
            self.assertNotRegex(workflow, r"actions/(?:checkout|upload-artifact|download-artifact)@v4")
            self.assertIn("flatpak-builder", workflow)
            self.assertIn("org.kde.Sdk//6.11", workflow)
            self.assertIn("org.kde.Platform//6.11", workflow)
            self.assertIn("com.riverbankcomputing.PyQt.BaseApp//6.11", workflow)
        self.assertIn("qboxflat-flatpak.flatpak", ci)
        self.assertIn("actions/upload-artifact@v6", ci)
        self.assertIn("actions/download-artifact@v6", ci)
        self.assertIn("tools/build_rpm.py", ci)
        self.assertIn("fedora:latest", ci)
        self.assertIn("opensuse/tumbleweed:latest", ci)
        self.assertIn("archlinux:latest", ci)
        self.assertIn("makepkg --noconfirm --syncdeps", ci)
        snap = yaml.safe_load((ROOT / "snap/snapcraft.yaml").read_text(encoding="utf-8"))
        from boxflat.ui_qt.branding import FORK_VERSION
        self.assertEqual(snap["version"], FORK_VERSION)
        self.assertEqual(snap["confinement"], "strict")
        snap_plugs = set(snap["apps"]["qboxflat"]["plugs"])
        for plug in (
            "desktop",
            "desktop-legacy",
            "wayland",
            "x11",
            "home",
            "serial-port",
            "joystick",
            "raw-usb",
            "hardware-observe",
        ):
            self.assertIn(plug, snap_plugs)
        snap_packages = set(snap["parts"]["qboxflat"]["stage-packages"])
        for dependency in (
            "python3-pyqt6",
            "python3-pyqt6.qtsvg",
            "python3-serial",
            "python3-yaml",
            "python3-evdev",
            "python3-psutil",
        ):
            self.assertIn(dependency, snap_packages)
        self.assertIn("snapcraft --destructive-mode", ci)
        self.assertIn("tools/build_source_archive.py", ci)
        self.assertIn("rpm -Uvh --nosignature", ci)
        self.assertIn("tools/build_source_archive.py", ci)
        self.assertIn("tools/build_deb.py", ci)
        self.assertIn("debian:unstable-slim", ci)
        self.assertIn("ubuntu:26.10", ci)
        self.assertIn("ubuntu:26.04", ci)
        self.assertIn("tools/build_source_archive.py", release)
        self.assertIn("tools/build_deb.py", release)
        self.assertIn("tools/build_rpm.py", release)
        self.assertIn("snapcraft --destructive-mode", release)
        self.assertIn("dist/qboxflat-*.snap", release)
        self.assertIn("SNAPCRAFT_STORE_CREDENTIALS", release)
        self.assertIn("snapcraft upload --release=edge", release)
        self.assertIn("secrets.RPM_SIGNING_KEY", release)
        self.assertIn("secrets.RPM_SIGNING_KEY_ID", release)
        self.assertIn("dist/qboxflat_*.deb", release)
        self.assertIn("softprops/action-gh-release@v2", release)
        self.assertIn("SHA256SUMS", release)
        self.assertIn("qboxflat-${GITHUB_REF_NAME#v}.flatpak", release)

    def test_qt_wrapper_handles_native_and_flatpak_paths(self):
        wrapper = (ROOT / "qboxflat.sh").read_text(encoding="utf-8")
        for token in (
            "io.github.sexol123.qBoxflat",
            "/usr/share/qboxflat/entrypoint.py",
            "/app/share/qboxflat/entrypoint.py",
            "--flatpak",
            "--ui qt",
        ):
            self.assertIn(token, wrapper)
        self.assertIn('exec python3 "$ENTRYPOINT"', wrapper)

    def test_readmes_document_standalone_qt_distribution(self):
        from boxflat.ui_qt.branding import APP_NAME, NATIVE_INSTALL_DIR, QT_APP_ID

        main_readme = (ROOT / "README.md").read_text(encoding="utf-8")
        qt_readme = (ROOT / "README-QT.md").read_text(encoding="utf-8")
        for readme in (main_readme, qt_readme):
            self.assertIn(APP_NAME, readme)
            self.assertIn(NATIVE_INSTALL_DIR, readme)
            self.assertIn(QT_APP_ID, readme)
            self.assertIn("Flatpak", readme)
        self.assertIn("Flatpak udev rule", main_readme)
        self.assertIn("~/.config/boxflat", main_readme)
        self.assertIn("install.sh", main_readme)
        self.assertIn("quick-install.sh", main_readme)
        self.assertIn("GitHub Releases", main_readme)
        self.assertIn("tools/upstream_sync.py --no-fetch", main_readme)
        self.assertIn("tools/bump_release.py", qt_readme)
        # The user-facing README is qBoxflat-only; upstream details live in README-QT.md.
        self.assertNotIn("gtk", main_readme.lower())

    def test_release_workflows_derive_version_from_canonical_branding(self):
        ci = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        release = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
        for workflow in (ci, release):
            self.assertNotRegex(workflow, r"FORK_VERSION\s*==\s*['\"]\d+\.\d+\.\d+")
            self.assertIn("format_version_label('')", workflow)
        self.assertIn('expected = f"v{FORK_VERSION}"', release)
        self.assertIn('git merge-base --is-ancestor "$GITHUB_SHA" origin/main', release)
        self.assertIn('qboxflat-${GITHUB_REF_NAME#v}.flatpak', release)

    def test_quick_installer_is_executable_and_matches_documented_flow(self):
        script = ROOT / "quick-install.sh"
        self.assertTrue(script.is_file())
        self.assertTrue(script.stat().st_mode & 0o111)
        contents = script.read_text(encoding="utf-8")
        for token in (
            "latest qBoxflat source",
            "main branch",
            "archive/refs/heads/main.tar.gz",
            "apt-get install",
            "dnf install",
            "pacman -S",
            'run_root bash "$install_script"',
            "qboxflat",
        ):
            self.assertIn(token, contents)

    def test_check_project_security_audit_passes(self):
        self.assertEqual(check_project.check_qt_security(), [])

    def test_upstream_policy_gate_passes(self):
        self.assertEqual(check_project.check_upstream_policy(), [])

    def test_upstream_sync_workflow_is_documented_consistently(self):
        docs = (ROOT / "docs" / "upstream-sync.md").read_text(encoding="utf-8")
        for token in (
            "tools/upstream_baseline.json",
            "tools/upstream_policy.py",
            "tools/upstream_sync.py --merge",
            "tools/upstream_sync.py --record-baseline --no-fetch",
            "fork-owned",
            "integration-seam",
            "shared-patch",
            "fork-replaced",
            "git checkout --theirs",
            "appstreamcli validate --no-net io.github.sexol123.qBoxflat.metainfo.xml",
        ):
            self.assertIn(token, docs)

        readme_qt = (ROOT / "README-QT.md").read_text(encoding="utf-8")
        for token in (
            "docs/upstream-sync.md",
            "tools/upstream_sync.py --merge",
            "tools/upstream_policy.py",
            "tools/upstream_baseline.json",
        ):
            self.assertIn(token, readme_qt)

        agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        for token in (
            "docs/upstream-sync.md",
            "tools/upstream_policy.py",
            "tools/upstream_baseline.json",
            "tools/upstream_sync.py",
        ):
            self.assertIn(token, agents)

        skill = (ROOT / ".agents/skills/qboxflat-workflow/SKILL.md").read_text(encoding="utf-8")
        for token in (
            "docs/upstream-sync.md",
            "tools/upstream_sync.py",
            "tools/upstream_policy.py",
            "tools/upstream_baseline.json",
            "integration-seam",
            "shared-patch",
            "fork-replaced",
        ):
            self.assertIn(token, skill)

    def test_ci_and_release_workflows_check_out_full_history(self):
        ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        release = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
        self.assertGreaterEqual(ci.count("fetch-depth: 0"), 2)
        self.assertIn("fetch-depth: 0", release)

    def test_tracked_urls_use_https(self):
        url_count, errors = check_project.audit_urls()
        self.assertGreater(url_count, 0)
        self.assertEqual(errors, [])

    def test_arch_pkgbuild_and_srcinfo_are_consistent(self) -> None:
        pkgbuild = (ROOT / "PKGBUILD").read_text(encoding="utf-8")
        srcinfo = (ROOT / ".SRCINFO").read_text(encoding="utf-8")
        for pkg in ("python-pyqt6", "qt6-svg", "python-pyserial", "python-yaml", "python-evdev", "python-psutil", "hicolor-icon-theme"):
            self.assertIn(f"'{pkg}'", pkgbuild)
            self.assertIn(f"depends = {pkg}", srcinfo)
        self.assertIn("pkgbase = qboxflat-git", srcinfo)
        self.assertIn("pkgname = qboxflat-git", srcinfo)
        self.assertIn("bash install.sh add-prefix", pkgbuild)


if __name__ == "__main__":
    unittest.main()
