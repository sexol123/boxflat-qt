#!/usr/bin/env python3
"""Prepare a qBoxflat release version and matching AppStream entry."""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from datetime import date
from html import escape
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
VERSION_RE = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")
BRANDING_ASSIGNMENT_RE = re.compile(r'(?m)^FORK_VERSION = "([^"]+)"$')
RELEASES_OPEN_RE = re.compile(r"<releases>\s*", re.DOTALL)
RELEASE_ENTRY_RE = re.compile(r"<release\b[^>]*>.*?</release>", re.DOTALL)


class ReleaseBumpError(ValueError):
    """Raised when release version files cannot be updated consistently."""


def _version_tuple(version: str) -> tuple[int, int, int]:
    match = VERSION_RE.fullmatch(version)
    if not match:
        raise ReleaseBumpError(f"Invalid release version {version!r}; expected MAJOR.MINOR.PATCH")
    major, minor, patch = (int(part) for part in match.groups())
    return major, minor, patch


def bump_release_files(
    version: str,
    notes: list[str],
    *,
    release_date: str | None = None,
    root: Path = ROOT,
) -> str:
    """Update canonical branding and prepend its AppStream release entry."""
    new_version = _version_tuple(version)
    cleaned_notes = [note.strip() for note in notes if note.strip()]
    if not cleaned_notes:
        raise ReleaseBumpError("Provide at least one non-empty --note")

    try:
        parsed_date = date.fromisoformat(release_date) if release_date else date.today()
    except ValueError as exc:
        raise ReleaseBumpError(f"Invalid release date {release_date!r}; expected YYYY-MM-DD") from exc

    branding_path = root / "boxflat/ui_qt/branding.py"
    metainfo_path = root / "io.github.sexol123.qBoxflat.metainfo.xml"
    snapcraft_path = root / "snap/snapcraft.yaml"
    branding = branding_path.read_text(encoding="utf-8")
    metainfo = metainfo_path.read_text(encoding="utf-8")
    snapcraft = snapcraft_path.read_text(encoding="utf-8") if snapcraft_path.exists() else None

    matches = list(BRANDING_ASSIGNMENT_RE.finditer(branding))
    if len(matches) != 1:
        raise ReleaseBumpError("Expected exactly one FORK_VERSION assignment in branding.py")
    current_version = matches[0].group(1)
    if new_version <= _version_tuple(current_version):
        raise ReleaseBumpError(
            f"New version {version} must be greater than current version {current_version}"
        )

    try:
        metadata = ET.fromstring(metainfo)
    except ET.ParseError as exc:
        raise ReleaseBumpError(f"Invalid AppStream XML: {exc}") from exc
    releases = metadata.findall("./releases/release")
    if not releases:
        raise ReleaseBumpError("No AppStream release entries found")
    metadata_version = releases[0].attrib.get("version", "")
    if metadata_version != current_version:
        raise ReleaseBumpError(
            f"Current AppStream version {metadata_version!r} does not match FORK_VERSION {current_version!r}"
        )

    open_match = RELEASES_OPEN_RE.search(metainfo)
    if open_match is None:
        raise ReleaseBumpError("Could not find AppStream <releases> element")
    entry_match = RELEASE_ENTRY_RE.search(metainfo, open_match.end())
    if entry_match is None:
        raise ReleaseBumpError("Could not find the first AppStream <release> entry")

    notes_xml = "\n".join(f"          <li>{escape(note)}</li>" for note in cleaned_notes)
    new_entry = (
        f'    <release version="{version}" date="{parsed_date.isoformat()}">\n'
        "      <description>\n"
        "        <ul>\n"
        f"{notes_xml}\n"
        "        </ul>\n"
        "      </description>\n"
        "    </release>\n"
    )
    updated_metainfo = metainfo[: entry_match.start()] + new_entry + metainfo[entry_match.start() :]
    try:
        ET.fromstring(updated_metainfo)
    except ET.ParseError as exc:
        raise ReleaseBumpError(f"Generated AppStream XML is invalid: {exc}") from exc

    updated_branding = branding[: matches[0].start(1)] + version + branding[matches[0].end(1) :]
    if snapcraft is not None:
        snap_version = re.compile(r"(?m)^version: ['\"]?([^'\"\n]+)['\"]?$")
        snap_matches = list(snap_version.finditer(snapcraft))
        if len(snap_matches) != 1 or snap_matches[0].group(1) != current_version:
            raise ReleaseBumpError("Snapcraft version does not match FORK_VERSION")
        snapcraft = snapcraft[: snap_matches[0].start(1)] + version + snapcraft[snap_matches[0].end(1) :]
    branding_path.write_text(updated_branding, encoding="utf-8")
    metainfo_path.write_text(updated_metainfo, encoding="utf-8")
    if snapcraft is not None:
        snapcraft_path.write_text(snapcraft, encoding="utf-8")
    return current_version


def _tag_exists(version: str, root: Path = ROOT) -> bool:
    result = subprocess.run(
        ["git", "tag", "--list", f"v{version}"],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    )
    return bool(result.stdout.strip())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", help="new MAJOR.MINOR.PATCH fork version")
    parser.add_argument(
        "--note",
        action="append",
        required=True,
        help="AppStream release note (repeat for multiple bullets)",
    )
    parser.add_argument("--date", help="release date as YYYY-MM-DD (default: today)")
    args = parser.parse_args(argv)

    try:
        _version_tuple(args.version)
        if _tag_exists(args.version):
            raise ReleaseBumpError(
                f"Tag v{args.version} already exists; release tags must not be reused"
            )
        current = bump_release_files(args.version, args.note, release_date=args.date)
    except (OSError, ReleaseBumpError, subprocess.SubprocessError) as exc:
        print(f"Release version was not updated: {exc}", file=sys.stderr)
        return 1

    print(f"Prepared qBoxflat {current} -> {args.version}.")
    print("Branding and the new top AppStream release entry are synchronized.")
    print(f"Next: review the metadata, run the project gate, merge, then push tag v{args.version}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
