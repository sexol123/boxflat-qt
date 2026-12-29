#!/usr/bin/env python3
# Copyright (c) 2026, Boxflat Qt/KDE contributors
"""Convert MOZA Pit House presets (.mzpreset / preset.json) to Boxflat YAML presets."""

from __future__ import annotations

import argparse
import json
import re
import sys
import zipfile
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from boxflat.curve import sanitize_preset_curve_settings


def _clamp_int(value: Any, low: int, high: int) -> int:
    return max(low, min(high, int(round(float(value)))))


def _gain_percent_to_byte(value: Any) -> int:
    """Convert Pit House 0..100% game effect gain to Boxflat 0..255 byte."""
    return _clamp_int(float(value) * 255.0 / 100.0, 0, 255)


def decode_ffb_curve(mapping: str) -> dict[str, int]:
    """Decode Pit House 12-char ``forceFeedbackMaping`` into Boxflat curve keys.

    Pit House stores 6 (x, y) pairs as raw character codes:
    ``[x0, y0, x1, y1, x2, y2, x3, y3, x4, y4, x5_unused, y5]``.
    """
    if not isinstance(mapping, str) or len(mapping) < 12:
        return {
            "ffb-curve-x1": 20,
            "ffb-curve-x2": 40,
            "ffb-curve-x3": 60,
            "ffb-curve-x4": 80,
            "ffb-curve-y1": 20,
            "ffb-curve-y2": 40,
            "ffb-curve-y3": 60,
            "ffb-curve-y4": 80,
            "ffb-curve-y5": 100,
        }

    raw = [ord(ch) for ch in mapping[:12]]
    return {
        "ffb-curve-x1": _clamp_int(raw[2], 0, 100),
        "ffb-curve-x2": _clamp_int(raw[4], 0, 100),
        "ffb-curve-x3": _clamp_int(raw[6], 0, 100),
        "ffb-curve-x4": _clamp_int(raw[8], 0, 100),
        "ffb-curve-y1": _clamp_int(raw[3], 0, 100),
        "ffb-curve-y2": _clamp_int(raw[5], 0, 100),
        "ffb-curve-y3": _clamp_int(raw[7], 0, 100),
        "ffb-curve-y4": _clamp_int(raw[9], 0, 100),
        "ffb-curve-y5": _clamp_int(raw[11], 0, 100),
    }


def convert_motor_params(dp: dict[str, Any]) -> dict[str, Any]:
    """Convert Pit House ``Motor`` deviceParams into Boxflat ``main`` + ``base`` sections."""
    max_angle = int(dp.get("maximumSteeringAngle", 450))
    game_max_angle = int(dp.get("maximumGameSteeringAngle", max_angle))
    soft_stiffness = dp.get("softLimitStiffness")
    road_eq_level = int(dp.get("roadEqLevel", 1))

    main_section = {
        "set-interpolation": 0,
        "set-spring-gain": _gain_percent_to_byte(dp.get("setGameSpringValue", 100)),
        "set-damper-gain": _gain_percent_to_byte(dp.get("setGameDampingValue", 50)),
        "set-inertia-gain": _gain_percent_to_byte(dp.get("setGameInertiaValue", 50)),
        "set-friction-gain": _gain_percent_to_byte(dp.get("setGameFrictionValue", 50)),
        "set-work-mode": 0,
    }

    base_section: dict[str, int] = {
        "limit": max_angle,
        "max-angle": game_max_angle,
        "ffb-strength": _clamp_int(dp.get("gameForceFeedbackStrength", 100) * 10, 0, 1000),
        "road-sensitivity": _clamp_int(road_eq_level * 4 + 10, 10, 50),
        "speed": _clamp_int(dp.get("maximumSteeringSpeed", 100) * 10, 0, 2000),
        "spring": _clamp_int(dp.get("mechanicalSpringStrength", 0) * 10, 0, 1000),
        "damper": _clamp_int(dp.get("mechanicalDamper", 0) * 10, 0, 1000),
        "torque": _clamp_int(dp.get("maximumTorque", 100), 50, 100),
        "inertia": _clamp_int(dp.get("naturalInertiaV2", 100) * 10, 1000, 5000),
        "friction": _clamp_int(dp.get("mechanicalFriction", 0) * 10, 0, 1000),
        "protection": 1 if dp.get("safeDrivingEnabled", False) else 0,
        "protection-mode": _clamp_int(dp.get("safeDrivingMode", 1), 1, 2),
        "natural-inertia": 1550,
        "speed-damping": _clamp_int(dp.get("speedDependentDamping", 0), 0, 100),
        "speed-damping-point": _clamp_int(dp.get("initialSpeedDependentDamping", 0), 0, 400),
        "soft-limit-stiffness": _clamp_int(soft_stiffness if soft_stiffness is not None else 278, 100, 500),
        "soft-limit-strength": _clamp_int(dp.get("softLimitStrength", 78), 56, 100),
        "soft-limit-retain": 1 if dp.get("softLimitGameForceStrength", 0) else 0,
        "equalizer1": _clamp_int(dp.get("equalizerGain1", 100), 0, 400),
        "equalizer2": _clamp_int(dp.get("equalizerGain2", 100), 0, 400),
        "equalizer3": _clamp_int(dp.get("equalizerGain3", 100), 0, 400),
        "equalizer4": _clamp_int(dp.get("equalizerGain4", 100), 0, 400),
        "equalizer5": _clamp_int(dp.get("equalizerGain5", 100), 0, 400),
        "equalizer6": _clamp_int(dp.get("equalizerGain6", 100), 0, 400),
    }
    base_section.update(decode_ffb_curve(dp.get("forceFeedbackMaping", "")))
    base_section["ffb-reverse"] = 1 if dp.get("gameForceFeedbackReversal", False) else 0

    return {
        "main": main_section,
        "base": base_section,
    }


def convert_pedals_params(dp: dict[str, Any]) -> dict[str, Any]:
    """Convert Pit House ``Pedals`` deviceParams into Boxflat ``pedals`` section."""
    pedals_section: dict[str, int] = {}
    for axis in ("throttle", "brake", "clutch"):
        pedals_section[f"{axis}-dir"] = 1 if dp.get(f"{axis}_outdir", 0) else 0
        pedals_section[f"{axis}-min"] = _clamp_int(dp.get(f"{axis}_min", 0), 0, 100)
        pedals_section[f"{axis}-max"] = _clamp_int(dp.get(f"{axis}_max", 100), 0, 100)
        for idx in range(1, 6):
            default_y = idx * 20
            pedals_section[f"{axis}-y{idx}"] = _clamp_int(
                dp.get(f"{axis}_nonlinear{idx}", default_y), 0, 100
            )

    return {
        "pedals": sanitize_preset_curve_settings("pedals", pedals_section),
    }


def convert_pithouse_preset(preset_json: dict[str, Any]) -> dict[str, Any]:
    """Convert a parsed Pit House ``preset.json`` dictionary to Boxflat preset YAML dict."""
    device_type = preset_json.get("deviceType")
    dp = preset_json.get("deviceParams")
    if not isinstance(dp, dict):
        raise ValueError("Missing or invalid 'deviceParams' in Pit House preset")

    result: dict[str, Any] = {
        "BoxflatPresetVersion": "1",
        "linked-process": "",
        "is-default": False,
    }

    if device_type == "Motor":
        result.update(convert_motor_params(dp))
    elif device_type == "Pedals":
        result.update(convert_pedals_params(dp))
    else:
        raise ValueError(f"Unsupported Pit House deviceType: {device_type!r}")

    return result


def load_pithouse_source(path: Path) -> dict[str, Any]:
    """Load ``preset.json`` from a ``.mzpreset`` zip archive, directory, or JSON file."""
    if path.is_dir():
        preset_file = path / "preset.json"
        if not preset_file.is_file():
            raise FileNotFoundError(f"Missing preset.json in {path}")
        return json.loads(preset_file.read_text(encoding="utf-8"))

    if path.suffix.lower() == ".mzpreset":
        with zipfile.ZipFile(path, "r") as zf:
            return json.loads(zf.read("preset.json").decode("utf-8"))

    return json.loads(path.read_text(encoding="utf-8"))


def convert_directory(source_dir: Path, output_dir: Path) -> list[Path]:
    """Convert all ``.mzpreset`` files in ``source_dir`` into ``output_dir``."""
    output_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []

    mzpresets = sorted(source_dir.glob("*.mzpreset"))
    sources: list[Path] = mzpresets if mzpresets else [
        p for p in sorted(source_dir.iterdir()) if p.is_dir() and (p / "preset.json").is_file()
    ]

    for src in sources:
        raw = load_pithouse_source(src)
        converted = convert_pithouse_preset(raw)
        name = str(raw.get("name") or src.stem).strip().replace("/", "-")
        name = re.sub(r"[-_\s]*Official\d*$", "", name, flags=re.IGNORECASE).strip() or "preset"
        dst = output_dir / f"{name}.yml"
        dst.write_text(
            yaml.safe_dump(converted, sort_keys=False, allow_unicode=True),
            encoding="utf-8",
        )
        written.append(dst)

    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "source",
        nargs="?",
        default=str(ROOT / "Moza presets"),
        help="Directory containing .mzpreset files or extracted preset folders",
    )
    parser.add_argument(
        "-o",
        "--output",
        default=str(ROOT / "data" / "presets"),
        help="Target directory for converted Boxflat .yml presets",
    )
    args = parser.parse_args(argv)

    written = convert_directory(Path(args.source), Path(args.output))
    print(f"Converted {len(written)} preset(s) into {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
