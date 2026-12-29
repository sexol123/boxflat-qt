# Copyright (c) 2026, Boxflat Qt/KDE contributors
"""Bundled preset seeding and validated YAML preset file import helpers."""

from __future__ import annotations

import os
import re
import shutil
from pathlib import Path
from typing import Any, Iterable

import yaml


VALID_PRESET_SECTIONS = {
    "BoxflatPresetVersion",
    "base",
    "main",
    "dash",
    "dash-colors",
    "wheel",
    "wheel-colors",
    "pedals",
    "sequential",
    "handbrake",
    "hpattern",
    "stalks",
}


def validate_preset_file(file_path: str | os.PathLike[str]) -> dict[str, Any]:
    """Load and validate a Boxflat preset YAML file.

    Raises ``FileNotFoundError`` if missing or ``ValueError`` if invalid YAML / schema.
    """
    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError(f"Preset file not found: {path}")

    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise ValueError(f"Invalid YAML in preset file '{path.name}': {exc}") from exc

    if not isinstance(data, dict) or not data:
        raise ValueError(f"Preset file '{path.name}' must contain a non-empty YAML mapping")

    if not (set(data.keys()) & VALID_PRESET_SECTIONS):
        raise ValueError(
            f"Preset file '{path.name}' does not contain any recognized Boxflat device sections"
        )

    return data


def seed_bundled_presets(data_path: str | os.PathLike[str], presets_path: str | os.PathLike[str]) -> list[str]:
    """Copy bundled presets from ``<data_path>/presets`` into ``presets_path`` without overwriting."""
    bundled_dir = Path(data_path) / "presets"
    if not bundled_dir.is_dir():
        return []

    target_dir = Path(os.path.expanduser(str(presets_path)))
    target_dir.mkdir(parents=True, exist_ok=True)

    copied: list[str] = []
    for src in sorted(bundled_dir.glob("*.yml")):
        if not src.is_file():
            continue
        dst = target_dir / src.name
        if dst.exists():
            continue
        shutil.copy2(src, dst)
        copied.append(src.name)

    return copied


def import_preset_file(
    source_path: str | os.PathLike[str],
    presets_path: str | os.PathLike[str],
    overwrite: bool = False,
) -> Path:
    """Validate and copy an external ``.yml`` / ``.yaml`` preset into ``presets_path``."""
    validate_preset_file(source_path)

    src = Path(source_path)
    target_dir = Path(os.path.expanduser(str(presets_path)))
    target_dir.mkdir(parents=True, exist_ok=True)

    raw_name = src.name
    lower_name = raw_name.lower()
    if lower_name.endswith(".yaml"):
        raw_stem = raw_name[:-5]
    elif lower_name.endswith(".yml"):
        raw_stem = raw_name[:-4]
    else:
        raw_stem = src.stem
    stem = raw_stem.strip().replace("/", "-").replace("\\", "-").strip(".") or "imported-preset"
    dst = target_dir / f"{stem}.yml"
    if not overwrite and dst.exists():
        if src.resolve() == dst.resolve():
            return dst
        counter = 2
        while (target_dir / f"{stem} ({counter}).yml").exists():
            counter += 1
        dst = target_dir / f"{stem} ({counter}).yml"

    shutil.copy2(src, dst)
    return dst


def list_preset_names(presets_path: str | os.PathLike[str]) -> list[str]:
    """Return sorted preset names (without ``.yml`` suffix) from ``presets_path``."""
    folder = Path(os.path.expanduser(str(presets_path)))
    if not folder.is_dir():
        return []

    names = [
        p.name[:-4]
        for p in folder.iterdir()
        if p.is_file() and p.name.endswith(".yml")
    ]
    names.sort()
    return names


_BASE_ORDER = ("R3", "R5", "R9", "R12", "R16", "R21", "Other")
_BASE_PATTERN = re.compile(r"(?:^|[\s\-_])(R(?:3|5|9|12|16|21))(?:$|[\s\-_])", re.IGNORECASE)

_GAME_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("Assetto Corsa Competizione", re.compile(r"(?:^|[\s\-_])ACC(?:$|[\s\-_])|Assetto Corsa Competizione", re.IGNORECASE)),
    ("Assetto Corsa Rally", re.compile(r"Assetto Corsa Rally", re.IGNORECASE)),
    ("Assetto Corsa", re.compile(r"(?:^|[\s\-_])AC(?:$|[\s\-_])|AC[\s\-_]Drift|Assetto Corsa", re.IGNORECASE)),
    ("Automobilista 2", re.compile(r"(?:^|[\s\-_])AMS2(?:$|[\s\-_])|Automobilista", re.IGNORECASE)),
    ("DiRT Rally 2.0", re.compile(r"(?:^|[\s\-_])DR2(?:$|[\s\-_])|Dirt Rally 2", re.IGNORECASE)),
    ("ETS2 / ATS", re.compile(r"ETS2|ATS|eurotrucks2|amtrucks", re.IGNORECASE)),
    ("F1", re.compile(r"(?:^|[\s\-_])F1(?:$|[\s\-_])|Formula[\s\-_]?1", re.IGNORECASE)),
    ("Forza Horizon 5", re.compile(r"Forza\s*Horizon\s*5|Forza5", re.IGNORECASE)),
    ("iRacing", re.compile(r"iRacing", re.IGNORECASE)),
    ("Karting", re.compile(r"Karting", re.IGNORECASE)),
    ("Le Mans Ultimate", re.compile(r"(?:^|[\s\-_])LMU(?:$|[\s\-_])|Le Mans Ultimate", re.IGNORECASE)),
    ("Need for Speed Heat", re.compile(r"Need for Speed Heat", re.IGNORECASE)),
    ("rFactor 2", re.compile(r"(?:^|[\s\-_])RF2(?:$|[\s\-_])|rFactor\s*2", re.IGNORECASE)),
)


def classify_preset_tags(
    preset_name: str,
    linked_process: str = "",
    sections: Iterable[str] | None = None,
) -> tuple[str, str]:
    """Return ``(base_tag, game_tag)`` for filtering presets in the UI."""
    name = str(preset_name or "").strip()
    base_match = _BASE_PATTERN.search(name)
    if base_match:
        base_tag = base_match.group(1).upper()
    else:
        base_tag = "Other"

    search_text = f"{name} {linked_process}".strip()
    game_tag = "General"
    for label, pattern in _GAME_RULES:
        if pattern.search(search_text):
            game_tag = label
            break

    return base_tag, game_tag


def sort_base_tags(tags: Iterable[str]) -> list[str]:
    """Sort base filter tags in hardware-lineup order."""
    order_map = {tag: index for index, tag in enumerate(_BASE_ORDER)}
    return sorted(set(tags), key=lambda tag: (order_map.get(tag, len(_BASE_ORDER)), tag))
