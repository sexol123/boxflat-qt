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

LANGUAGE_CODES: tuple[str, ...] = (
    "auto",
    "en",
    "de",
    "fr",
    "es",
    "it",
    "ru",
    "uk",
    "pl",
    "pt",
    "nl",
    "ro",
    "el",
    "zh",
    "ja",
    "ko",
    "tt",
    "kk",
    "be",
    "mo",
    "tr",
    "cs",
    "sk",
    "hu",
    "sv",
    "da",
    "fi",
    "nb",
    "bg",
    "hr",
    "sr",
    "sl",
    "lt",
    "lv",
    "et",
    "zh_TW",
    "id",
    "vi",
    "th",
    "hi",
    "az",
    "uz",
    "ka",
    "hy",
    "ky",
    "ca",
    "sq",
    "is",
    "mk",
    "ar",
    "he",
    "fa",
    "ru_old",
    "la",
    "swg",
    "en_PT",
)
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
    "日本語",
    "한국어",
    "Татарча",
    "Қазақша",
    "Беларуская",
    "Moldovenească",
    "Türkçe",
    "Čeština",
    "Slovenčina",
    "Magyar",
    "Svenska",
    "Dansk",
    "Suomi",
    "Norsk bokmål",
    "Български",
    "Hrvatski",
    "Српски",
    "Slovenščina",
    "Lietuvių",
    "Latviešu",
    "Eesti",
    "繁體中文",
    "Bahasa Indonesia",
    "Tiếng Việt",
    "ไทย",
    "हिन्दी",
    "Azərbaycanca",
    "Oʻzbekcha",
    "ქართული",
    "Հայերեն",
    "Кыргызча",
    "Català",
    "Shqip",
    "Íslenska",
    "Македонски",
    "العربية",
    "עברית",
    "فارسی",
    "Русскій (дореф.)",
    "Lingua Latīna",
    "Schwäbisch",
    "Pirate English",
)
SUPPORTED_LANGUAGES: tuple[str, ...] = (
    "en",
    "de",
    "fr",
    "es",
    "it",
    "ru",
    "uk",
    "pl",
    "pt",
    "nl",
    "ro",
    "el",
    "zh",
    "ja",
    "ko",
    "tt",
    "kk",
    "be",
    "mo",
    "tr",
    "cs",
    "sk",
    "hu",
    "sv",
    "da",
    "fi",
    "nb",
    "bg",
    "hr",
    "sr",
    "sl",
    "lt",
    "lv",
    "et",
    "zh_TW",
    "id",
    "vi",
    "th",
    "hi",
    "az",
    "uz",
    "ka",
    "hy",
    "ky",
    "ca",
    "sq",
    "is",
    "mk",
    "ar",
    "he",
    "fa",
    "ru_old",
    "la",
    "swg",
    "en_PT",
)

_active_language: str = "en"
_translations: dict[str, str] = {}


_TRADITIONAL_CHINESE_TAGS = frozenset(
    {"zh_tw", "zh_hk", "zh_mo", "zh_hant", "zh_hant_tw", "zh_hant_hk"}
)
RTL_LANGUAGES: frozenset[str] = frozenset({"ar", "he", "fa"})
BONUS_LANGUAGE_SEPARATOR_BEFORE: str = "ru_old"


def is_rtl_language(lang: str | None = None) -> bool:
    """Return whether *lang* (or the active language) uses right-to-left layout."""
    target = _active_language if lang is None else resolve_language(lang)
    return target in RTL_LANGUAGES


def _match_locale_tag(locale: str) -> str | None:
    cleaned = locale.strip().lower()
    if not cleaned:
        return None
    base = cleaned.split(".", 1)[0].split("@", 1)[0].replace("-", "_")
    if base in _TRADITIONAL_CHINESE_TAGS:
        return "zh_TW"
    for lang in SUPPORTED_LANGUAGES:
        if base == lang.lower():
            return lang
    short = base.split("_", 1)[0]
    if short == "iw":
        return "he"
    if short in SUPPORTED_LANGUAGES:
        return short
    return None


def normalize_language_code(value: str | int | None) -> str:
    """Normalize a stored setting value or combo index into a language code."""
    if isinstance(value, int) and not isinstance(value, bool):
        if 0 <= value < len(LANGUAGE_CODES):
            return LANGUAGE_CODES[value]
        return "auto"
    if isinstance(value, str):
        cleaned = value.strip().lower()
        if cleaned == "auto":
            return "auto"
        matched = _match_locale_tag(cleaned)
        if matched is not None:
            return matched
    return "auto"


def detect_system_language() -> str:
    """Detect a supported language from Qt's system locale or POSIX env vars."""
    for env_key in ("LC_ALL", "LC_MESSAGES", "LANG"):
        env_val = os.environ.get(env_key, "").strip()
        if env_val and env_val.lower() not in ("c", "posix"):
            matched = _match_locale_tag(env_val)
            if matched is not None:
                return matched
            return "en"

    locale_name = QLocale.system().name() or ""
    matched = _match_locale_tag(locale_name)
    if matched is not None:
        return matched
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
_PRESET_DESC_RE = re.compile(r"^Load or configure the '(.+)' preset\.$")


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
    m = _PRESET_DESC_RE.match(text)
    if m:
        return tr_format("Load or configure the '{name}' preset.", name=m.group(1))
    return text


def tr_format(template: str, **kwargs: Any) -> str:
    """Translate *template* and format placeholders safely."""
    translated = _translations.get(template, template)
    try:
        return translated.format(**kwargs)
    except (KeyError, IndexError, ValueError):
        return template.format(**kwargs)
