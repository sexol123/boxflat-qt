# Copyright (c) 2026, Boxflat Qt/KDE contributors
"""Tests for MOZA Pit House preset conversion and bundled Moza R3 presets."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from boxflat.ui_qt.presets_io import validate_preset_file
from tools.convert_pithouse_presets import (
    convert_pithouse_preset,
    decode_ffb_curve,
)


class PitHousePresetConverterTests(unittest.TestCase):
    def test_decode_ffb_curve_non_linear(self) -> None:
        curve = decode_ffb_curve("\u0000\u0000\u0008\u000f\u001b)0>GQ\u0000d")
        self.assertEqual(
            curve,
            {
                "ffb-curve-x1": 8,
                "ffb-curve-x2": 27,
                "ffb-curve-x3": 48,
                "ffb-curve-x4": 71,
                "ffb-curve-y1": 15,
                "ffb-curve-y2": 41,
                "ffb-curve-y3": 62,
                "ffb-curve-y4": 81,
                "ffb-curve-y5": 100,
            },
        )

    def test_convert_motor_preset_scaling_and_flags(self) -> None:
        raw = {
            "deviceType": "Motor",
            "deviceParams": {
                "maximumSteeringAngle": 90,
                "maximumGameSteeringAngle": 450,
                "gameForceFeedbackStrength": 70,
                "maximumTorque": 100,
                "maximumSteeringSpeed": 160,
                "mechanicalSpringStrength": 25,
                "mechanicalDamper": 65,
                "mechanicalFriction": 55,
                "naturalInertiaV2": 200,
                "speedDependentDamping": 45,
                "initialSpeedDependentDamping": 80,
                "safeDrivingEnabled": True,
                "safeDrivingMode": 2,
                "softLimitStiffness": 500,
                "softLimitStrength": 100,
                "softLimitGameForceStrength": 0,
                "roadEqLevel": 1,
                "equalizerGain1": 130,
                "equalizerGain2": 140,
                "equalizerGain3": 130,
                "equalizerGain4": 100,
                "equalizerGain5": 70,
                "equalizerGain6": 30,
                "setGameSpringValue": 100,
                "setGameDampingValue": 50,
                "setGameInertiaValue": 50,
                "setGameFrictionValue": 50,
                "gameForceFeedbackReversal": True,
                "forceFeedbackMaping": "\u0000\u0000\u0014\u0014((<<PP\u0000d",
            },
        }
        converted = convert_pithouse_preset(raw)
        self.assertEqual(converted["BoxflatPresetVersion"], "1")
        self.assertFalse(converted["is-default"])
        self.assertEqual(converted["main"]["set-interpolation"], 0)
        self.assertEqual(converted["main"]["set-spring-gain"], 255)
        self.assertEqual(converted["main"]["set-damper-gain"], 128)
        self.assertEqual(converted["main"]["set-inertia-gain"], 128)
        self.assertEqual(converted["main"]["set-friction-gain"], 128)

        base = converted["base"]
        self.assertEqual(base["limit"], 90)
        self.assertEqual(base["max-angle"], 450)
        self.assertEqual(base["ffb-strength"], 700)
        self.assertEqual(base["speed"], 1600)
        self.assertEqual(base["spring"], 250)
        self.assertEqual(base["damper"], 650)
        self.assertEqual(base["friction"], 550)
        self.assertEqual(base["inertia"], 2000)
        self.assertEqual(base["protection"], 1)
        self.assertEqual(base["protection-mode"], 2)
        self.assertEqual(base["soft-limit-stiffness"], 500)
        self.assertEqual(base["soft-limit-strength"], 100)
        self.assertEqual(base["ffb-reverse"], 1)

    def test_convert_pedals_preset(self) -> None:
        raw = {
            "deviceType": "Pedals",
            "deviceParams": {
                "throttle_outdir": 0,
                "throttle_min": 0,
                "throttle_max": 100,
                "throttle_nonlinear1": 20,
                "throttle_nonlinear2": 40,
                "throttle_nonlinear3": 60,
                "throttle_nonlinear4": 80,
                "throttle_nonlinear5": 100,
                "brake_outdir": 0,
                "brake_min": 0,
                "brake_max": 100,
                "brake_nonlinear1": 20,
                "brake_nonlinear2": 40,
                "brake_nonlinear3": 60,
                "brake_nonlinear4": 80,
                "brake_nonlinear5": 100,
                "clutch_outdir": 0,
                "clutch_min": 0,
                "clutch_max": 100,
                "clutch_nonlinear1": 20,
                "clutch_nonlinear2": 40,
                "clutch_nonlinear3": 60,
                "clutch_nonlinear4": 80,
                "clutch_nonlinear5": 100,
            },
        }
        converted = convert_pithouse_preset(raw)
        self.assertIn("pedals", converted)
        self.assertEqual(converted["pedals"]["brake-max"], 100)
        self.assertEqual(converted["pedals"]["throttle-y3"], 60)

    def test_all_bundled_presets_are_valid(self) -> None:
        presets = sorted((ROOT / "data" / "presets").glob("*.yml"))
        self.assertGreaterEqual(len(presets), 29)
        for preset_path in presets:
            data = validate_preset_file(preset_path)
            self.assertEqual(data["BoxflatPresetVersion"], "1")


if __name__ == "__main__":
    unittest.main()
