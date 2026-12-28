# Copyright (c) 2026, Serhii Malieiev (qBoxflat)
# Based on Boxflat by Tomasz Pakuła (GPL-3.0-only)
"""Lightweight localization support for qBoxflat's Qt6/KDE frontend."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import yaml
from PyQt6.QtCore import QLocale

LANGUAGE_CODES: tuple[str, ...] = ("auto", "en", "de", "fr", "es", "it", "ru", "uk", "pl", "pt", "nl", "ro", "el", "zh")
LANGUAGE_LABELS: tuple[str, ...] = (
    "Automatic (system)",
    "English",
    "Deutsch",
    "Français",
    "Español",
    "Italiano",
    "Русский",
    "Українська",
    "Polski",
    "Português (Brasil)",
    "Nederlands",
    "Română",
    "Ελληνικά",
    "简体中文",
)
SUPPORTED_LANGUAGES: tuple[str, ...] = ("en", "de", "fr", "es", "it", "ru", "uk", "pl", "pt", "nl", "ro", "el", "zh")

_active_language: str = "en"
_translations: dict[str, str] = {}


def normalize_language_code(value: str | int | None) -> str:
    """Normalize a stored setting value or combo index into a language code."""
    if isinstance(value, int) and not isinstance(value, bool):
        if 0 <= value < len(LANGUAGE_CODES):
            return LANGUAGE_CODES[value]
        return "auto"
    if isinstance(value, str):
        cleaned = value.strip().lower()
        if cleaned in LANGUAGE_CODES:
            return cleaned
        short = cleaned.split(".", 1)[0].split("_", 1)[0].split("-", 1)[0]
        if short in SUPPORTED_LANGUAGES:
            return short
    return "auto"


def detect_system_language() -> str:
    """Detect a supported language from Qt's system locale or POSIX env vars."""
    for env_key in ("LC_ALL", "LC_MESSAGES", "LANG"):
        env_val = os.environ.get(env_key, "").strip()
        if env_val and env_val.lower() not in ("c", "posix"):
            short = env_val.split(".", 1)[0].split("_", 1)[0].split("-", 1)[0].lower()
            if short in SUPPORTED_LANGUAGES:
                return short
            if short:
                return "en"

    locale_name = QLocale.system().name() or ""
    short = locale_name.split("_", 1)[0].split("-", 1)[0].lower()
    if short in SUPPORTED_LANGUAGES:
        return short
    return "en"


def resolve_language(configured: str | int | None) -> str:
    """Resolve *configured* ('auto' or explicit code) to a concrete language."""
    code = normalize_language_code(configured)
    if code == "auto":
        return detect_system_language()
    return code if code in SUPPORTED_LANGUAGES else "en"


def _find_translation_file(lang: str, data_path: str | None = None) -> Path | None:
    if lang == "en" or lang not in SUPPORTED_LANGUAGES:
        return None
    candidates: list[Path] = []
    if data_path:
        candidates.append(Path(data_path).resolve() / "i18n" / f"{lang}.yml")
    repo_root = Path(__file__).resolve().parents[2]
    candidates.append(repo_root / "data" / "i18n" / f"{lang}.yml")
    for path in candidates:
        if path.is_file():
            return path
    return None


def load_translations(lang: str, data_path: str | None = None) -> dict[str, str]:
    """Load YAML translation mapping for *lang* (empty dict for English)."""
    path = _find_translation_file(lang, data_path)
    if path is None:
        return {}
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        return {}
    return {
        str(k): str(v)
        for k, v in raw.items()
        if isinstance(k, str) and isinstance(v, str) and v
    }


def translation_available(configured: str | int | None, data_path: str | None = None) -> bool:
    """Return whether a language file completely covers the English source keys."""
    resolved = resolve_language(configured)
    if resolved == "en":
        return True
    translations = load_translations(resolved, data_path)
    reference = load_translations("de", data_path)
    return bool(translations) and bool(reference) and reference.keys() <= translations.keys()


def set_active_language(configured: str | int | None = "auto", data_path: str | None = None) -> str:
    """Activate translations for *configured* and return the resolved language code."""
    global _active_language, _translations
    resolved = resolve_language(configured)
    _active_language = resolved
    _translations = load_translations(resolved, data_path)
    return resolved


def get_active_language() -> str:
    """Return the currently active concrete language code."""
    return _active_language


_LIMIT_RE = re.compile(r"^Limit = (\d+)°$")
_DEFAULT_PRESET_RE = re.compile(r"^Default: (.+)$")
_ROTARY_MODE_RE = re.compile(r"^Rotary (\d+) mode$")
_WHEEL_ID_RE = re.compile(r"^Device disconnected\. Trying wheel id: (.+)\.\.\.$")


def tr(text: str) -> str:
    """Translate *text* using the active language dictionary, falling back to *text*."""
    if not isinstance(text, str) or not text:
        return text
    if text in _translations:
        return _translations[text]
    m = _LIMIT_RE.match(text)
    if m:
        return tr_format("Limit = {limit}°", limit=m.group(1))
    m = _DEFAULT_PRESET_RE.match(text)
    if m:
        return tr_format("Default: {name}", name=m.group(1))
    m = _ROTARY_MODE_RE.match(text)
    if m:
        return tr_format("Rotary {n} mode", n=m.group(1))
    m = _WHEEL_ID_RE.match(text)
    if m:
        return tr_format("Device disconnected. Trying wheel id: {id}...", id=m.group(1))
    return text


def tr_format(template: str, **kwargs: Any) -> str:
    """Translate *template* and format placeholders safely."""
    translated = _translations.get(template, template)
    try:
        return translated.format(**kwargs)
    except (KeyError, IndexError, ValueError):
        return template.format(**kwargs)
