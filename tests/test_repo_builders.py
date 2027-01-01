from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools.build_arch_repo import build_arch_repo
from tools.build_rpm_repo import build_rpm_repo, render_repo_file


def _gen_ephemeral_gpg_key(gnupg_home: Path) -> tuple[str, dict[str, str]]:
    gnupg_home.mkdir(mode=0o700, exist_ok=True)
    env = os.environ.copy()
    env["GNUPGHOME"] = str(gnupg_home)
    batch_cfg = (
        "%echo Generating test key\n"
        "Key-Type: RSA\n"
        "Key-Length: 2048\n"
        "Name-Real: qBoxflat Repo Test\n"
        "Name-Email: repo-test@example.invalid\n"
        "Expire-Date: 0\n"
        "%no-protection\n"
        "%commit\n"
    )
    subprocess.run(["gpg", "--batch", "--gen-key"], input=batch_cfg, text=True, env=env, check=True)
    key_list = subprocess.run(
        ["gpg", "--list-secret-keys", "--with-colons"],
        capture_output=True,
        text=True,
        env=env,
        check=True,
    )
    for line in key_list.stdout.splitlines():
        if line.startswith("fpr:"):
            return line.split(":")[9], env
    raise RuntimeError("Failed to generate ephemeral GPG key")


class TestRepoBuilders(unittest.TestCase):
    def test_render_repo_file_contains_https_baseurl_and_gpgkey(self) -> None:
        text = render_repo_file(
            repo_id="qboxflat",
            name="qBoxflat (fedora)",
            base_url="https://sexol123.github.io/qBoxflat/rpm/fedora/",
        )
        self.assertIn("baseurl=https://sexol123.github.io/qBoxflat/rpm/fedora\n", text)
        self.assertIn("gpgkey=https://sexol123.github.io/qBoxflat/rpm/fedora/RPM-GPG-KEY-QBOXFLAT\n", text)
        self.assertIn("repo_gpgcheck=1\n", text)

    def test_build_rpm_repo_stages_package_creates_repo_and_signs_repomd(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            rpm_file = tmp_path / "qboxflat-0.3.2-1.fc45.noarch.rpm"
            rpm_file.write_bytes(b"fake-rpm-payload")
            repo_dir = tmp_path / "rpm" / "fedora"

            key_id, env = _gen_ephemeral_gpg_key(tmp_path / "gnupg")
            real_run = subprocess.run

            def fake_run(cmd, *args, **kwargs):
                if cmd and cmd[0] == "createrepo_c":
                    repodata = Path(kwargs["cwd"]) / "repodata"
                    repodata.mkdir(parents=True, exist_ok=True)
                    (repodata / "repomd.xml").write_text("<repomd/>", encoding="utf-8")
                    return subprocess.CompletedProcess(cmd, 0)
                return real_run(cmd, *args, **kwargs)

            old_gnupg = os.environ.get("GNUPGHOME")
            os.environ["GNUPGHOME"] = env["GNUPGHOME"]
            try:
                with mock.patch("tools.build_rpm_repo.subprocess.run", side_effect=fake_run):
                    build_rpm_repo([rpm_file], repo_dir, distro="fedora", gpg_key_id=key_id)
            finally:
                if old_gnupg is None:
                    os.environ.pop("GNUPGHOME", None)
                else:
                    os.environ["GNUPGHOME"] = old_gnupg

            self.assertTrue((repo_dir / "packages" / rpm_file.name).is_file())
            self.assertTrue((repo_dir / "qboxflat.repo").is_file())
            self.assertTrue((repo_dir / "RPM-GPG-KEY-QBOXFLAT").is_file())
            real_run(
                [
                    "gpg",
                    "--batch",
                    "--verify",
                    str(repo_dir / "repodata" / "repomd.xml.asc"),
                    str(repo_dir / "repodata" / "repomd.xml"),
                ],
                env=env,
                check=True,
                capture_output=True,
            )

    def test_build_arch_repo_stages_package_signs_and_invokes_repo_add(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            pkg_file = tmp_path / "qboxflat-0.3.2-1-any.pkg.tar.zst"
            pkg_file.write_bytes(b"fake-arch-pkg")
            repo_dir = tmp_path / "arch" / "x86_64"

            key_id, env = _gen_ephemeral_gpg_key(tmp_path / "gnupg")
            real_run = subprocess.run
            captured_cmds: list[list[str]] = []

            def fake_run(cmd, *args, **kwargs):
                if cmd and cmd[0] == "repo-add":
                    captured_cmds.append(list(cmd))
                    (Path(kwargs["cwd"]) / "qboxflat.db.tar.gz").write_bytes(b"db")
                    return subprocess.CompletedProcess(cmd, 0)
                return real_run(cmd, *args, **kwargs)

            old_gnupg = os.environ.get("GNUPGHOME")
            os.environ["GNUPGHOME"] = env["GNUPGHOME"]
            try:
                with mock.patch("tools.build_arch_repo.subprocess.run", side_effect=fake_run):
                    build_arch_repo([pkg_file], repo_dir, gpg_key_id=key_id)
            finally:
                if old_gnupg is None:
                    os.environ.pop("GNUPGHOME", None)
                else:
                    os.environ["GNUPGHOME"] = old_gnupg

            staged = repo_dir / pkg_file.name
            sig = repo_dir / f"{pkg_file.name}.sig"
            self.assertTrue(staged.is_file())
            self.assertTrue(sig.is_file())
            self.assertTrue((repo_dir / "RPM-GPG-KEY-QBOXFLAT").is_file())
            self.assertEqual(
                captured_cmds,
                [["repo-add", "--sign", "--key", key_id, "qboxflat.db.tar.gz", pkg_file.name]],
            )
            real_run(
                ["gpg", "--batch", "--verify", str(sig), str(staged)],
                env=env,
                check=True,
                capture_output=True,
            )


if __name__ == "__main__":
    unittest.main()
