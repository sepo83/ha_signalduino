"""Tests for current config-entry options schema validation."""

import unittest

from ha_signalduino.const import (
    CONF_APPROVED_DEVICES,
    CONF_GATEWAY_CAN_RECEIVE,
    CONF_GATEWAY_CAN_TRANSMIT,
    CONF_GATEWAY_FREQUENCY_HZ,
    CONF_LEARNING_DURATION,
    CONF_OPTIONS_SCHEMA_VERSION,
    CONF_PENDING_DEVICES,
    CONF_PROTOCOL_WHITELIST,
    CONF_SOURCE_ID,
    OPTIONS_SCHEMA_VERSION,
)
from ha_signalduino.migrations import (
    gateway_data_matches_current_schema,
    migrate_options_from_v2,
    migrate_options_from_v3,
    options_match_current_schema,
)


class OptionsSchemaTests(unittest.TestCase):
    def test_accepts_complete_current_options(self) -> None:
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
        options = {
            CONF_OPTIONS_SCHEMA_VERSION: OPTIONS_SCHEMA_VERSION,
            CONF_PROTOCOL_WHITELIST: ["0.4"],
            CONF_LEARNING_DURATION: 60,
            CONF_PENDING_DEVICES: {},
            CONF_APPROVED_DEVICES: {"weather0.4_P0.4#01011111": device},
        }

        self.assertTrue(options_match_current_schema(options))

    def test_rejects_legacy_or_incomplete_options(self) -> None:
        valid = {
            CONF_OPTIONS_SCHEMA_VERSION: OPTIONS_SCHEMA_VERSION,
            CONF_PROTOCOL_WHITELIST: ["3"],
            CONF_LEARNING_DURATION: 120,
            CONF_PENDING_DEVICES: {},
            CONF_APPROVED_DEVICES: {},
        }

        for options in (
            {**valid, CONF_OPTIONS_SCHEMA_VERSION: 1},
            {key: value for key, value in valid.items() if key != CONF_PENDING_DEVICES},
            {**valid, CONF_PROTOCOL_WHITELIST: "3"},
            {**valid, CONF_PROTOCOL_WHITELIST: ["unknown"]},
            {**valid, CONF_LEARNING_DURATION: True},
            {
                **valid,
                CONF_APPROVED_DEVICES: {
                    "legacy": {"encoding": "ev1527", "address": "legacy"}
                },
            },
        ):
            with self.subTest(options=options):
                self.assertFalse(options_match_current_schema(options))

    def test_rejects_device_key_that_does_not_match_encoding_and_address(self) -> None:
        device = {
            "protocol_id": "0.4",
            "encoding": "weather0.4",
            "address": "P0.4#01011111",
            "command": "sample",
            "raw_bits": "0" * 32,
            "name": "Patio sensor",
            "role": "weather",
            "area_id": None,
        }
        options = {
            CONF_OPTIONS_SCHEMA_VERSION: OPTIONS_SCHEMA_VERSION,
            CONF_PROTOCOL_WHITELIST: ["0.4"],
            CONF_LEARNING_DURATION: 60,
            CONF_PENDING_DEVICES: {},
            CONF_APPROVED_DEVICES: {"weather0.4_other": device},
        }

        self.assertFalse(options_match_current_schema(options))

    def test_validates_complete_current_gateway_data(self) -> None:
        valid = {
            CONF_SOURCE_ID: "rf-gateway-433",
            CONF_GATEWAY_FREQUENCY_HZ: 433_920_000,
            CONF_GATEWAY_CAN_RECEIVE: True,
            CONF_GATEWAY_CAN_TRANSMIT: False,
        }

        self.assertTrue(gateway_data_matches_current_schema(valid))
        for data in (
            {key: value for key, value in valid.items() if key != CONF_SOURCE_ID},
            {**valid, CONF_SOURCE_ID: ""},
            {**valid, CONF_GATEWAY_FREQUENCY_HZ: True},
            {**valid, CONF_GATEWAY_FREQUENCY_HZ: 868_300_000},
            {**valid, CONF_GATEWAY_CAN_RECEIVE: 1},
        ):
            with self.subTest(data=data):
                self.assertFalse(gateway_data_matches_current_schema(data))

    def test_migrates_v030_default_whitelist_without_changing_custom_lists(self) -> None:
        base = {
            CONF_OPTIONS_SCHEMA_VERSION: 2,
            CONF_LEARNING_DURATION: 60,
            CONF_PENDING_DEVICES: {},
            CONF_APPROVED_DEVICES: {},
        }
        default_options = {
            **base,
            CONF_PROTOCOL_WHITELIST: ["0.1", "3", "32.1", "41", "204"],
        }
        custom_options = {
            **base,
            CONF_PROTOCOL_WHITELIST: ["3", "204"],
        }

        migrated_default = migrate_options_from_v2(
            default_options, 433_920_000
        )
        migrated_custom = migrate_options_from_v2(custom_options)

        self.assertIsNotNone(migrated_default)
        assert migrated_default is not None
        self.assertEqual(migrated_default[CONF_OPTIONS_SCHEMA_VERSION], OPTIONS_SCHEMA_VERSION)
        self.assertEqual(
            migrated_default[CONF_PROTOCOL_WHITELIST],
            ["0.1", "3", "32.1", "41"],
        )
        self.assertIsNotNone(migrated_custom)
        assert migrated_custom is not None
        self.assertEqual(
            migrated_custom[CONF_PROTOCOL_WHITELIST],
            ["3", "204"],
        )
        self.assertTrue(options_match_current_schema(migrated_custom))

        migrated_868 = migrate_options_from_v2(
            default_options, 868_350_000
        )
        self.assertIsNotNone(migrated_868)
        assert migrated_868 is not None
        self.assertEqual(
            migrated_868[CONF_PROTOCOL_WHITELIST],
            ["125", "204", "205"],
        )

    def test_rejects_incomplete_v2_options_during_migration(self) -> None:
        self.assertIsNone(
            migrate_options_from_v2({
                CONF_OPTIONS_SCHEMA_VERSION: 2,
                CONF_PROTOCOL_WHITELIST: ["3"],
                CONF_LEARNING_DURATION: 60,
                CONF_PENDING_DEVICES: {},
            })
        )

    def test_migrates_v040_default_whitelist_without_changing_custom_lists(self) -> None:
        base = {
            CONF_OPTIONS_SCHEMA_VERSION: 3,
            CONF_LEARNING_DURATION: 60,
            CONF_PENDING_DEVICES: {},
            CONF_APPROVED_DEVICES: {},
        }
        default_options = {
            **base,
            CONF_PROTOCOL_WHITELIST: ["0.1", "3", "32.1", "41", "125", "204"],
        }
        custom_options = {
            **base,
            CONF_PROTOCOL_WHITELIST: ["125", "204"],
        }

        migrated_default = migrate_options_from_v3(
            default_options, 868_350_000
        )
        migrated_custom = migrate_options_from_v3(custom_options)

        self.assertIsNotNone(migrated_default)
        assert migrated_default is not None
        self.assertEqual(
            migrated_default[CONF_PROTOCOL_WHITELIST],
            ["125", "204", "205"],
        )
        self.assertIsNotNone(migrated_custom)
        assert migrated_custom is not None
        self.assertEqual(migrated_custom[CONF_PROTOCOL_WHITELIST], ["125", "204"])


if __name__ == "__main__":
    unittest.main()
