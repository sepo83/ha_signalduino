"""Regression tests for translation source and entity key consistency."""

from __future__ import annotations

import json
from pathlib import Path
import unittest

from ha_signalduino.const import RF_DIAGNOSTIC_STATUSES


ROOT = Path(__file__).parents[1]
ENTITY_KEYS = {
    ("switch", "learning_mode"),
    ("sensor", "learning_time_remaining"),
    ("sensor", "weather_temperature"),
    ("sensor", "weather_humidity"),
    ("sensor", "weather_pressure"),
    ("sensor", "weather_battery"),
    ("sensor", "weather_wind_direction"),
    ("sensor", "weather_wind_speed"),
    ("sensor", "weather_gust_speed"),
    ("sensor", "weather_rainfall"),
    ("sensor", "weather_uv_index"),
    ("sensor", "weather_illuminance"),
    ("sensor", "rf_quality"),
    ("sensor", "rf_status"),
    ("event", "button"),
    ("event", "doorbell"),
    ("event", "remote"),
    ("event", "gateway_activity"),
}


def _leaf_paths(value, prefix=()):
    if not isinstance(value, dict):
        return {prefix}
    paths = set()
    for key, item in value.items():
        paths.update(_leaf_paths(item, prefix + (key,)))
    return paths


def _key_paths(value):
    if not isinstance(value, dict):
        return set()
    paths = set()
    for key, item in value.items():
        paths.add((key,))
        paths.update((key,) + path for path in _key_paths(item))
    return paths


class TranslationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.strings = json.loads((ROOT / "strings.json").read_text(encoding="utf-8"))
        cls.translations = {
            path.stem: json.loads(path.read_text(encoding="utf-8"))
            for path in (ROOT / "translations").glob("*.json")
        }

    def test_translations_match_source_structure(self) -> None:
        expected = _key_paths(self.strings)
        for language, translation in self.translations.items():
            with self.subTest(language=language):
                self.assertEqual(_key_paths(translation), expected)

    def test_all_entity_translation_keys_are_present(self) -> None:
        actual = {
            (platform, key)
            for platform, entities in self.strings["entity"].items()
            for key in entities
        }
        self.assertEqual(actual, ENTITY_KEYS)

    def test_translations_preserve_description_placeholders(self) -> None:
        import re

        source_leaves = _leaf_paths(self.strings)
        expected_placeholders = {
            path: set(re.findall(r"\{[^{}]+\}", self._value_at(self.strings, path)))
            for path in source_leaves
        }
        for language, translation in self.translations.items():
            for path, placeholders in expected_placeholders.items():
                if placeholders:
                    actual = self._value_at(translation, path)
                    self.assertEqual(
                        set(re.findall(r"\{[^{}]+\}", actual)),
                        placeholders,
                        (language, path),
                    )

    def test_user_facing_branding_uses_ha_signalduino(self) -> None:
        manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
        logo = (ROOT / "assets" / "logo.svg").read_text(encoding="utf-8")

        self.assertEqual(manifest["name"], "HA SignalDuino")
        self.assertEqual(
            self.strings["options"]["step"]["init"]["title"],
            "HA SignalDuino settings",
        )
        self.assertEqual(
            self.translations["en"]["options"]["step"]["init"]["title"],
            "HA SignalDuino settings",
        )
        self.assertEqual(
            self.translations["de"]["options"]["step"]["init"]["title"],
            "HA SignalDuino-Einstellungen",
        )
        self.assertIn(">HA SignalDuino</text>", logo)
        self.assertNotIn(">ha_signalduino</text>", logo)

    def test_branding_change_preserves_technical_identifiers(self) -> None:
        manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
        const_source = (ROOT / "const.py").read_text(encoding="utf-8")

        self.assertEqual(manifest["domain"], "ha_signalduino")
        self.assertEqual(ROOT.name, "ha_signalduino")
        self.assertIn('ESPHOME_MS_EVENT = "esphome.signalduino_ms"', const_source)

    def test_rf_status_states_match_runtime_contract(self) -> None:
        states = self.strings["entity"]["sensor"]["rf_status"]["state"]

        self.assertEqual(tuple(states), RF_DIAGNOSTIC_STATUSES)

    def test_custom_integration_and_hacs_metadata(self) -> None:
        manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
        hacs = json.loads((ROOT / "hacs.json").read_text(encoding="utf-8"))
        readme = (ROOT / "README.md").read_text(encoding="utf-8")

        self.assertEqual(manifest["codeowners"], ["@sepo83"])
        self.assertEqual(manifest["dependencies"], [])
        self.assertEqual(
            manifest["documentation"],
            "https://github.com/sepo83/ha_signalduino",
        )
        self.assertEqual(
            manifest["issue_tracker"],
            "https://github.com/sepo83/ha_signalduino/issues",
        )
        self.assertEqual(manifest["integration_type"], "hub")
        self.assertEqual(
            hacs,
            {
                "name": "HA SignalDuino",
                "content_in_root": True,
                "homeassistant": "2026.12.0",
            },
        )
        self.assertIn("Home Assistant 2026.12.0 or newer", readme)
        self.assertIn("Fine Offset WH31 / DP50", readme)
        self.assertIn("Fine Offset WH25 / WH25A / WH32B", readme)
        self.assertNotIn("switch or the start button", readme)

    @staticmethod
    def _value_at(value, path):
        for key in path:
            value = value[key]
        return value


if __name__ == "__main__":
    unittest.main()
