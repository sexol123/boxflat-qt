from __future__ import annotations

import gzip
import hashlib
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools.build_apt_repo import build_apt_repo
from tools.build_deb import build_deb


class TestAptRepo(unittest.TestCase):
    def test_builds_apt_repo_indexes_and_gpg_signature(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            deb_dir = tmp_path / "deb"
            site_root = tmp_path / "gh-pages"
            apt_dir = site_root / "apt"

            deb_path = build_deb(deb_dir)

            # Generate an ephemeral passwordless GPG key for signing verification
            gnupg_home = tmp_path / "gnupg"
            gnupg_home.mkdir(mode=0o700)
            env = os.environ.copy()
            env["GNUPGHOME"] = str(gnupg_home)
            batch_cfg = (
                "%echo Generating test key\n"
                "Key-Type: RSA\n"
                "Key-Length: 2048\n"
                "Name-Real: qBoxflat Test\n"
                "Name-Email: test@example.invalid\n"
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
            key_id = ""
            for line in key_list.stdout.splitlines():
                if line.startswith("fpr:"):
                    key_id = line.split(":")[9]
                    break
            self.assertTrue(key_id)

            old_gnupg = os.environ.get("GNUPGHOME")
            os.environ["GNUPGHOME"] = str(gnupg_home)
            try:
                build_apt_repo([deb_path], apt_dir, gpg_key_id=key_id, site_root=site_root)
            finally:
                if old_gnupg is None:
                    os.environ.pop("GNUPGHOME", None)
                else:
                    os.environ["GNUPGHOME"] = old_gnupg

            pooled = apt_dir / "pool" / "main" / "q" / "qboxflat" / deb_path.name
            self.assertTrue(pooled.is_file())
            self.assertTrue((site_root / "index.html").is_file())
            self.assertTrue((site_root / ".nojekyll").is_file())
            self.assertTrue((apt_dir / "qboxflat-archive-keyring.gpg").is_file())
            self.assertTrue((apt_dir / "KEY.gpg").is_file())

            release_text = (apt_dir / "dists" / "stable" / "Release").read_text(encoding="utf-8")
            self.assertIn("Architectures: all amd64", release_text)
            for arch in ("all", "amd64"):
                pkg_file = apt_dir / "dists" / "stable" / "main" / f"binary-{arch}" / "Packages"
                pkg_gz = apt_dir / "dists" / "stable" / "main" / f"binary-{arch}" / "Packages.gz"
                self.assertTrue(pkg_file.is_file())
                self.assertTrue(pkg_gz.is_file())
                pkg_text = pkg_file.read_text(encoding="utf-8")
                self.assertIn("Package: qboxflat", pkg_text)
                self.assertEqual(gzip.decompress(pkg_gz.read_bytes()), pkg_file.read_bytes())
                sha256 = hashlib.sha256(pkg_file.read_bytes()).hexdigest()
                self.assertIn(sha256, release_text)

            subprocess.run(
                [
                    "gpg",
                    "--batch",
                    "--verify",
                    str(apt_dir / "dists" / "stable" / "Release.gpg"),
                    str(apt_dir / "dists" / "stable" / "Release"),
                ],
                env=env,
                check=True,
                capture_output=True,
            )
            subprocess.run(
                ["gpg", "--batch", "--verify", str(apt_dir / "dists" / "stable" / "InRelease")],
                env=env,
                check=True,
                capture_output=True,
            )


if __name__ == "__main__":
    unittest.main()
