"""Tests for config entry and options migrations."""

import unittest

from ha_signalduino.const import (
    CONF_APPROVED_DEVICES,
    CONF_LEARNING_DURATION,
    CONF_OPTIONS_SCHEMA_VERSION,
    CONF_PENDING_DEVICES,
    CONF_PROTOCOL_WHITELIST,
    DEFAULT_LEARNING_DURATION,
    OPTIONS_SCHEMA_VERSION,
)
from ha_signalduino.migrations import migrate_options_v1_to_v2
from ha_signalduino.protocols import DEFAULT_PROTOCOL_IDS


class OptionsMigrationTests(unittest.TestCase):
    def test_migrates_existing_devices_without_losing_user_data(self) -> None:
        device = {
            "protocol_id": "0.4",
            "encoding": "weather0.4",
            "address": "P0.4#01011111",
            "command": "sample",
            "raw_bits": "0" * 32,
            "name": "Patio sensor",
            "role": "weather",
            "area_id": "outside",
        }

        migrated = migrate_options_v1_to_v2(
            {
                CONF_PROTOCOL_WHITELIST: ["0.4"],
                CONF_LEARNING_DURATION: "60",
                CONF_PENDING_DEVICES: {},
                CONF_APPROVED_DEVICES: {"weather0.4_P0.4#01011111": device},
            }
        )

        self.assertEqual(
            migrated[CONF_OPTIONS_SCHEMA_VERSION], OPTIONS_SCHEMA_VERSION
        )
        self.assertEqual(migrated[CONF_LEARNING_DURATION], 60)
        self.assertEqual(
            migrated[CONF_APPROVED_DEVICES]["weather0.4_P0.4#01011111"],
            device,
        )

    def test_fills_defaults_and_normalizes_legacy_missing_fields(self) -> None:
        migrated = migrate_options_v1_to_v2(
            {
                CONF_PENDING_DEVICES: {"legacy": {"encoding": "ev1527"}},
                CONF_APPROVED_DEVICES: {"invalid": "not-a-device"},
                CONF_LEARNING_DURATION: "invalid",
            }
        )

        self.assertEqual(
            migrated[CONF_PROTOCOL_WHITELIST], list(DEFAULT_PROTOCOL_IDS)
        )
        self.assertEqual(migrated[CONF_LEARNING_DURATION], DEFAULT_LEARNING_DURATION)
        self.assertEqual(migrated[CONF_APPROVED_DEVICES], {})
        candidate = migrated[CONF_PENDING_DEVICES]["legacy"]
        self.assertEqual(candidate["address"], "legacy")
        self.assertEqual(candidate["raw_bits"], "")
        self.assertIsNone(candidate["name"])
        self.assertIsNone(candidate["role"])
        self.assertIsNone(candidate["area_id"])


if __name__ == "__main__":
    unittest.main()
